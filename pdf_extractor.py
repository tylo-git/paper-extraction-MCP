"""
PDF提取模块 - 使用LLM一次性提取所有内容
"""
import os
import json
import re
from typing import Dict, List, Optional
from pathlib import Path
import pdfplumber
import pandas as pd
from datetime import datetime
from openai import OpenAI


class PDFExtractor:
    """PDF文件提取器类 - 使用LLM提取metadata和治理措施"""
    
    def __init__(self, papers_dir: str = "papers", output_dir: str = "outputs", config: dict = None):
        self.papers_dir = Path(papers_dir)
        self.output_dir = Path(output_dir)
        self.csv_dir = self.output_dir / "csv"
        self.json_dir = self.output_dir / "json"
        
        # 创建输出目录
        self.csv_dir.mkdir(parents=True, exist_ok=True)
        self.json_dir.mkdir(parents=True, exist_ok=True)
        
        # 加载配置
        self.config = config or self._load_config()
        
        # 初始化LLM客户端
        self.llm_client = None
        if self.config.get("llm_config", {}).get("enabled", False):
            self._init_llm_client()
    
    def _load_config(self) -> dict:
        """加载配置文件"""
        config_path = Path("config.json")
        if config_path.exists():
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}
    
    def _init_llm_client(self):
        """初始化LLM客户端"""
        llm_config = self.config.get("llm_config", {})
        provider = llm_config.get("provider", "openai")
        
        # 优先从配置文件获取API密钥，其次从环境变量获取
        api_key = llm_config.get("api_key") or os.getenv("OPENAI_API_KEY")
        if not api_key:
            print("警告: 未配置API密钥，LLM提取将被禁用")
            print("  请在config.json的llm_config中设置api_key字段")
            self.config["llm_config"]["enabled"] = False
            return
        
        try:
            if provider == "openai":
                api_base = llm_config.get("api_base", "")
                if api_base:
                    self.llm_client = OpenAI(api_key=api_key, base_url=api_base)
                    print(f"✓ LLM客户端初始化成功")
                    print(f"  API地址: {api_base}")
                    print(f"  模型: {llm_config.get('model', 'gpt-4o')}")
                else:
                    self.llm_client = OpenAI(api_key=api_key)
                    print(f"✓ LLM客户端初始化成功 (模型: {llm_config.get('model', 'gpt-4o')})")
            else:
                print(f"警告: 不支持的LLM提供商: {provider}")
                self.config["llm_config"]["enabled"] = False
        except Exception as e:
            print(f"LLM客户端初始化失败: {str(e)}")
            self.config["llm_config"]["enabled"] = False
    
    def get_pdf_files(self) -> List[Path]:
        """获取papers目录中的所有PDF文件"""
        if not self.papers_dir.exists():
            self.papers_dir.mkdir(parents=True, exist_ok=True)
            return []
        
        pdf_files = list(self.papers_dir.glob("*.pdf"))
        return pdf_files
    
    def extract_text_from_pdf(self, pdf_path: Path) -> str:
        """从PDF文件中提取文本"""
        text = ""
        try:
            with pdfplumber.open(pdf_path) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
        except Exception as e:
            print(f"  ✗ 提取PDF文本时出错: {str(e)}")
        
        return text
    
    def extract_with_llm(self, pdf_path: Path, full_text: str) -> Dict:
        """使用LLM一次性提取所有内容"""
        
        if not self.llm_client:
            print("  ✗ LLM客户端未初始化，无法提取")
            return self._get_empty_result(pdf_path)
        
        llm_config = self.config.get("llm_config")
        model = llm_config.get("model")
        temperature = llm_config.get("temperature")
        
        # 获取提取prompt（支持字符串或数组格式）
        extraction_prompt = self.config.get("extraction_prompt", "")
        
        # 如果是数组，用换行符连接
        if isinstance(extraction_prompt, list):
            extraction_prompt = "\n".join(extraction_prompt)
        
        if not extraction_prompt:
            print("  ✗ 未找到extraction_prompt配置")
            return self._get_empty_result(pdf_path)
        
        # 检查文本长度，GPT-4o上下文约128k tokens（约50万字符）
        # 设置安全阈值为100k字符
        max_chars = 100000
        prompt_overhead = len(extraction_prompt) + 500  # prompt + system message
        
        if len(full_text) + prompt_overhead <= max_chars:
            # 文本不长，一次性提取
            print(f"  使用单次API调用提取所有信息...")
            return self._extract_single_call(pdf_path, full_text, extraction_prompt, model, temperature)
        else:
            # 文本太长，分块处理
            print(f"  文本较长({len(full_text)}字符)，使用分块策略...")
            return self._extract_with_chunks(pdf_path, full_text, extraction_prompt, model, temperature, max_chars)
    
    def _extract_single_call(self, pdf_path: Path, full_text: str, extraction_prompt: str, model: str, temperature: float) -> Dict:
        """单次API调用提取"""
        try:
            response = self.llm_client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": "You are an academic information extraction assistant specialized in typhoon disaster governance research."},
                    {"role": "user", "content": f"{extraction_prompt}\n\n===PAPER FULL TEXT===\n\n{full_text}"}
                ],
                temperature=temperature,
                response_format={"type": "json_object"}
            )
            
            result = json.loads(response.choices[0].message.content)
            print(f"  ✓ 提取完成")
            
            return self._format_result(pdf_path, result)
            
        except Exception as e:
            print(f"  ✗ 提取失败: {str(e)}")
            return self._get_empty_result(pdf_path)
    
    def _extract_with_chunks(self, pdf_path: Path, full_text: str, extraction_prompt: str, model: str, temperature: float, max_chars: int) -> Dict:
        """分块提取并合并结果"""
        # 计算每块大小（留出prompt空间）
        chunk_size = max_chars - len(extraction_prompt) - 1000
        
        # 分块
        chunks = []
        start = 0
        while start < len(full_text):
            end = min(start + chunk_size, len(full_text))
            chunks.append(full_text[start:end])
            start = end
        
        print(f"  分为{len(chunks)}块处理...")
        
        # 提取每块
        all_results = []
        for i, chunk in enumerate(chunks, 1):
            print(f"  处理第{i}/{len(chunks)}块...")
            try:
                response = self.llm_client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": "You are an academic information extraction assistant specialized in typhoon disaster governance research."},
                        {"role": "user", "content": f"{extraction_prompt}\n\n===PAPER CHUNK {i}/{len(chunks)}===\n\n{chunk}"}
                    ],
                    temperature=temperature,
                    response_format={"type": "json_object"}
                )
                
                result = json.loads(response.choices[0].message.content)
                all_results.append(result)
                print(f"    ✓ 第{i}块提取完成")
                
            except Exception as e:
                print(f"    ✗ 第{i}块提取失败: {str(e)}")
                continue
        
        if not all_results:
            print(f"  ✗ 所有块都提取失败")
            return self._get_empty_result(pdf_path)
        
        # 合并结果
        print(f"  合并{len(all_results)}块结果...")
        merged = self._merge_chunk_results(all_results)
        
        return self._format_result(pdf_path, merged)
    
    def _merge_chunk_results(self, results: List[Dict]) -> Dict:
        """合并多个块的提取结果"""
        if not results:
            return {}
        
        # 元数据字段：取第一个非空值
        merged = {}
        metadata_fields = ["论文DOI", "题目", "期刊名称", "作者机构", "发表日期"]
        
        for field in metadata_fields:
            for result in results:
                value = result.get(field, "")
                if value and value not in ["", "无", "unknown"]:
                    merged[field] = value
                    break
            if field not in merged:
                merged[field] = ""
        
        # 措施字段：合并所有列表并去重
        measure_fields = ["检测预警措施", "工程防护措施", "应急响应措施", "灾后恢复措施", "政策管理措施", "数字技术措施", "其他措施"]
        
        for field in measure_fields:
            all_measures = []
            for result in results:
                measures = result.get(field, [])
                if isinstance(measures, list):
                    all_measures.extend(measures)
            
            # 去重但保持顺序
            seen = set()
            unique_measures = []
            for m in all_measures:
                if m and m not in seen:
                    seen.add(m)
                    unique_measures.append(m)
            
            merged[field] = unique_measures
        
        return merged
    
    def _format_result(self, pdf_path: Path, result_data: Dict) -> Dict:
        """格式化提取结果"""
        # LLM返回的是中文字段名，需要映射到内部字段名
        
        # 构建最终结果
        final_result = {
            "pdf_name": pdf_path.name,
            "pdf_path": str(pdf_path.absolute()),
            "extraction_time": datetime.now().isoformat(),
            "extraction_method": "LLM智能提取（单次调用）",
            
            # 元数据（从中文字段名映射）
            "doi": result_data.get("论文DOI", ""),
            "title": result_data.get("题目", ""),
            "journal": result_data.get("期刊名称", ""),
            "author_institutions": result_data.get("作者机构", ""),
            "publication_date": result_data.get("发表日期", ""),
            
            # 台风治理措施（7类，从中文字段名映射，列表转为字符串）
            "detection_warning_measures": self._join_measures(result_data.get("检测预警措施", [])),
            "engineering_measures": self._join_measures(result_data.get("工程防护措施", [])),
            "emergency_measures": self._join_measures(result_data.get("应急响应措施", [])),
            "recovery_measures": self._join_measures(result_data.get("灾后恢复措施", [])),
            "policy_measures": self._join_measures(result_data.get("政策管理措施", [])),
            "digital_technology_measures": self._join_measures(result_data.get("数字技术措施", [])),
            "other_measures": self._join_measures(result_data.get("其他措施", []))
        }
        
        return final_result
    
    def _join_measures(self, measures: list) -> str:
        """将措施列表转换为字符串"""
        if not measures or not isinstance(measures, list):
            return ""
        # 将列表项用换行或分号连接
        return "\n".join([f"- {m}" for m in measures if m])
    
    def _get_empty_result(self, pdf_path: Path) -> Dict:
        """获取空结果（当LLM提取失败时）"""
        return {
            "pdf_name": pdf_path.name,
            "pdf_path": str(pdf_path.absolute()),
            "extraction_time": datetime.now().isoformat(),
            "extraction_method": "提取失败",
            "doi": "",
            "title": "",
            "journal": "",
            "author_institutions": "",
            "publication_date": "",
            "detection_warning_measures": "",
            "engineering_measures": "",
            "emergency_measures": "",
            "recovery_measures": "",
            "policy_measures": "",
            "digital_technology_measures": "",
            "other_measures": ""
        }
    
    def save_to_json(self, data: Dict, output_path: Path):
        """保存为JSON文件"""
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            print(f"  ✓ JSON文件已保存: {output_path}")
        except Exception as e:
            print(f"  ✗ 保存JSON文件失败: {str(e)}")
    
    def save_to_csv(self, data: Dict, output_path: Path):
        """保存为CSV文件"""
        try:
            df = pd.DataFrame([data])
            df.to_csv(output_path, index=False, encoding='utf-8-sig')
            print(f"  ✓ CSV文件已保存: {output_path}")
        except Exception as e:
            print(f"  ✗ 保存CSV文件失败: {str(e)}")
    
    def process_single_pdf(self, pdf_path: Path) -> Dict:
        """处理单个PDF文件"""
        print(f"\n正在处理: {pdf_path.name}")
        
        # 1. 提取文本
        print(f"  提取PDF文本...")
        full_text = self.extract_text_from_pdf(pdf_path)
        
        if not full_text.strip():
            print(f"  ✗ 未能提取到文本内容")
            return self._get_empty_result(pdf_path)
        
        print(f"  ✓ 提取到 {len(full_text)} 字符")
        
        # 2. 使用LLM提取所有内容
        result = self.extract_with_llm(pdf_path, full_text)
        
        # 不再保存单个文件，只返回结果
        return result
    
    def process_all_pdfs(self) -> List[Dict]:
        """处理所有PDF文件"""
        pdf_files = self.get_pdf_files()
        
        if not pdf_files:
            print("未找到PDF文件")
            return []
        
        results = []
        for pdf_path in pdf_files:
            result = self.process_single_pdf(pdf_path)
            results.append(result)
        
        # 所有PDF处理完后，生成汇总文件
        if results:
            print(f"\n所有PDF处理完成，正在生成汇总文件...")
            self._save_consolidated_files(results)
        
        return results
    
    def _save_consolidated_files(self, results: List[Dict]):
        """保存汇总文件（单个CSV + 单个JSON）"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # 保存汇总JSON
            json_path = self.json_dir / f"all_papers_{timestamp}.json"
            with open(json_path, 'w', encoding='utf-8') as f:
                json.dump(results, f, ensure_ascii=False, indent=2)
            print(f"✓ 汇总JSON已保存: {json_path}")
            
            # 保存汇总CSV
            csv_path = self.csv_dir / f"all_papers_{timestamp}.csv"
            df = pd.DataFrame(results)
            df.to_csv(csv_path, index=False, encoding='utf-8-sig')
            print(f"✓ 汇总CSV已保存: {csv_path}")
            
        except Exception as e:
            print(f"✗ 保存汇总文件失败: {str(e)}")
