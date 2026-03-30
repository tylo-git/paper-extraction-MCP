@echo off
chcp 65001 >nul
echo ========================================
echo Paper Extraction MCP - Quick Setup
echo ========================================
echo.

REM 检查Python
echo [1/4] 检查Python环境...
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ 未找到Python，请先安装Python 3.8+
    echo 下载地址: https://www.python.org/downloads/
    pause
    exit /b 1
)
echo ✓ Python已安装

REM 安装依赖
echo.
echo [2/4] 安装Python依赖包...
pip install -r requirements.txt
if errorlevel 1 (
    echo ❌ 依赖安装失败
    pause
    exit /b 1
)
echo ✓ 依赖安装完成

REM 创建配置文件
echo.
echo [3/4] 创建配置文件...
if not exist config.json (
    copy config.json.template config.json >nul
    echo ✓ 已创建config.json
    echo ⚠ 请编辑config.json，设置你的API密钥
) else (
    echo ✓ config.json已存在
)

REM 创建目录
echo.
echo [4/4] 创建必要目录...
if not exist papers mkdir papers
if not exist outputs mkdir outputs
if not exist outputs\json mkdir outputs\json
if not exist outputs\csv mkdir outputs\csv
echo ✓ 目录创建完成

echo.
echo ========================================
echo ✅ 配置完成！
echo ========================================
echo.
echo 📝 下一步：
echo 1. 编辑 config.json，设置你的OpenAI API密钥
echo 2. 将PDF文件放入 papers 目录
echo 3. Configure Claude Desktop (see CLAUDE_SETUP.md)
echo 4. Restart Claude Desktop
echo.
echo 💡 测试服务器：python server.py
echo.
pause
