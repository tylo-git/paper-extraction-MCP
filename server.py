#!/usr/bin/env python3
"""
Paper Extraction MCP Server
MCP-based academic paper information extraction server
"""
import asyncio
import json
import sys
from pathlib import Path
from typing import Any, Sequence

# 添加父目录到路径以导入pdf_extractor
parent_dir = Path(__file__).parent.parent
sys.path.insert(0, str(parent_dir / "src"))

from pdf_extractor import PDFExtractor

try:
    from mcp.server import Server
    from mcp.types import (
        Resource,
        Tool,
        TextContent,
        ImageContent,
        EmbeddedResource,
    )
    import mcp.server.stdio
except ImportError:
    print("错误: 未安装mcp包")
    print("请运行: pip install mcp")
    sys.exit(1)


# 创建MCP服务器实例
app = Server("paper-extraction")

# 全局提取器实例
extractor = None


def init_extractor():
    """初始化PDF提取器"""
    global extractor
    if extractor is None:
        # 使用当前目录的配置
        config_path = Path(__file__).parent / "config.json"
        if config_path.exists():
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
        else:
            config = {}
        
        papers_dir = Path(__file__).parent / "papers"
        output_dir = Path(__file__).parent / "outputs"
        
        extractor = PDFExtractor(
            papers_dir=str(papers_dir),
            output_dir=str(output_dir),
            config=config
        )
    return extractor


@app.list_resources()
async def list_resources() -> list[Resource]:
    """列出可用的资源（已提取的论文结果）"""
    ext = init_extractor()
    resources = []
    
    # 列出所有已提取的JSON文件
    json_dir = ext.json_dir
    if json_dir.exists():
        for json_file in json_dir.glob("*.json"):
            resources.append(
                Resource(
                    uri=f"paper://{json_file.stem}",
                    name=f"论文: {json_file.stem}",
                    mimeType="application/json",
                    description=f"已提取的论文信息: {json_file.stem}"
                )
            )
    
    return resources


@app.read_resource()
async def read_resource(uri: str) -> str:
    """读取资源内容"""
    if not uri.startswith("paper://"):
        raise ValueError(f"不支持的URI格式: {uri}")
    
    paper_name = uri.replace("paper://", "")
    ext = init_extractor()
    
    json_path = ext.json_dir / f"{paper_name}.json"
    if not json_path.exists():
        raise FileNotFoundError(f"未找到论文结果: {paper_name}")
    
    with open(json_path, 'r', encoding='utf-8') as f:
        return f.read()


@app.list_tools()
async def list_tools() -> list[Tool]:
    """列出可用的工具"""
    return [
        Tool(
            name="list_papers",
            description="列出papers目录中的所有PDF文件",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
        Tool(
            name="extract_paper",
            description="提取单个PDF论文的元数据和台风治理措施信息",
            inputSchema={
                "type": "object",
                "properties": {
                    "pdf_name": {
                        "type": "string",
                        "description": "PDF文件名（包含.pdf扩展名）"
                    }
                },
                "required": ["pdf_name"]
            }
        ),
        Tool(
            name="extract_all_papers",
            description="提取papers目录中所有PDF论文的信息",
            inputSchema={
                "type": "object",
                "properties": {},
                "required": []
            }
        ),
        Tool(
            name="get_extraction_result",
            description="获取已提取的论文结果（JSON格式）",
            inputSchema={
                "type": "object",
                "properties": {
                    "pdf_name": {
                        "type": "string",
                        "description": "PDF文件名（不含.pdf扩展名）"
                    }
                },
                "required": ["pdf_name"]
            }
        )
    ]


@app.call_tool()
async def call_tool(name: str, arguments: Any) -> Sequence[TextContent | ImageContent | EmbeddedResource]:
    """处理工具调用"""
    ext = init_extractor()
    
    if name == "list_papers":
        # 列出所有PDF文件
        pdf_files = ext.get_pdf_files()
        if not pdf_files:
            return [TextContent(
                type="text",
                text="papers目录中没有PDF文件。\n请将PDF文件放入papers目录。"
            )]
        
        file_list = "\n".join([f"{i+1}. {pdf.name}" for i, pdf in enumerate(pdf_files)])
        return [TextContent(
            type="text",
            text=f"找到 {len(pdf_files)} 个PDF文件:\n\n{file_list}"
        )]
    
    elif name == "extract_paper":
        # 提取单个PDF
        pdf_name = arguments.get("pdf_name")
        if not pdf_name:
            return [TextContent(
                type="text",
                text="错误: 请提供pdf_name参数"
            )]
        
        pdf_path = ext.papers_dir / pdf_name
        if not pdf_path.exists():
            return [TextContent(
                type="text",
                text=f"错误: 未找到文件 {pdf_name}\n请检查文件名是否正确。"
            )]
        
        # 执行提取
        result = ext.process_single_pdf(pdf_path)
        
        # 格式化输出
        output = f"""
✅ 提取完成: {pdf_name}

📄 **论文元数据**
- DOI: {result.get('doi', 'N/A')}
- 标题: {result.get('title', 'N/A')}
- 期刊: {result.get('journal', 'N/A')}
- 作者机构: {result.get('author_institutions', 'N/A')}
- 发表日期: {result.get('publication_date', 'N/A')}

📊 **提取的治理措施类别（7类）**
- 检测预警: {'✓' if result.get('detection_warning_measures') else '✗'}
- 工程防护: {'✓' if result.get('engineering_measures') else '✗'}
- 应急响应: {'✓' if result.get('emergency_measures') else '✗'}
- 灾后恢复: {'✓' if result.get('recovery_measures') else '✗'}
- 政策管理: {'✓' if result.get('policy_measures') else '✗'}
- 数字技术: {'✓' if result.get('digital_technology_measures') else '✗'}
- 其他措施: {'✓' if result.get('other_measures') else '✗'}

📁 **输出文件**
- JSON: {ext.json_dir / f"{pdf_path.stem}.json"}
- CSV: {ext.csv_dir / f"{pdf_path.stem}.csv"}

💡 使用 get_extraction_result 工具查看完整的提取结果。
"""
        return [TextContent(type="text", text=output)]
    
    elif name == "extract_all_papers":
        # 提取所有PDF
        pdf_files = ext.get_pdf_files()
        if not pdf_files:
            return [TextContent(
                type="text",
                text="papers目录中没有PDF文件。"
            )]
        
        results = ext.process_all_pdfs()
        
        # 统计结果
        success_count = sum(1 for r in results if r.get('title'))
        
        output = f"""
✅ 批量提取完成

📊 **统计信息**
- 总文件数: {len(pdf_files)}
- 成功提取: {success_count}
- 失败: {len(pdf_files) - success_count}

📁 **输出位置**
- JSON文件: {ext.json_dir}
- CSV文件: {ext.csv_dir}
- 汇总CSV: {ext.csv_dir / 'summary_all_papers_*.csv'}

💡 使用 get_extraction_result 工具查看单个论文的详细结果。
"""
        return [TextContent(type="text", text=output)]
    
    elif name == "get_extraction_result":
        # 获取提取结果
        pdf_name = arguments.get("pdf_name")
        if not pdf_name:
            return [TextContent(
                type="text",
                text="错误: 请提供pdf_name参数"
            )]
        
        json_path = ext.json_dir / f"{pdf_name}.json"
        if not json_path.exists():
            return [TextContent(
                type="text",
                text=f"错误: 未找到提取结果 {pdf_name}.json\n请先使用 extract_paper 工具提取该论文。"
            )]
        
        with open(json_path, 'r', encoding='utf-8') as f:
            result = json.load(f)
        
        # 格式化输出
        output = f"""
📄 **论文元数据**
DOI: {result.get('doi', 'N/A')}
标题: {result.get('title', 'N/A')}
期刊: {result.get('journal', 'N/A')}
作者机构: {result.get('author_institutions', 'N/A')}
发表日期: {result.get('publication_date', 'N/A')}

---

🎯 **台风治理措施（7类）**

1️⃣ **检测预警措施**
{result.get('detection_warning_measures', '（无相关内容）')}

2️⃣ **工程防护措施**
{result.get('engineering_measures', '（无相关内容）')}

3️⃣ **应急响应措施**
{result.get('emergency_measures', '（无相关内容）')}

4️⃣ **灾后恢复措施**
{result.get('recovery_measures', '（无相关内容）')}

5️⃣ **政策管理措施**
{result.get('policy_measures', '（无相关内容）')}

6️⃣ **数字技术措施**
{result.get('digital_technology_measures', '（无相关内容）')}

7️⃣ **其他措施**
{result.get('other_measures', '（无相关内容）')}
"""
        return [TextContent(type="text", text=output)]
    
    else:
        return [TextContent(
            type="text",
            text=f"错误: 未知的工具 {name}"
        )]


async def main():
    """主函数"""
    # 使用stdio传输运行服务器
    async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
        await app.run(
            read_stream,
            write_stream,
            app.create_initialization_options()
        )


if __name__ == "__main__":
    asyncio.run(main())
