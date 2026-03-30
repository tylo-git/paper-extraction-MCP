# Setting Up Paper Extraction MCP in Claude Desktop

This guide walks you through configuring and using Paper Extraction MCP with Claude Desktop.

## Prerequisites

1. Claude Desktop installed
2. Python 3.8+
3. An OpenAI-compatible API key

## Setup (5 Steps)

### Step 1: Install Dependencies

```bash
cd paper-extraction-MCP
pip install -r requirements.txt
```

### Step 2: Configure API Key

```bash
cp config.json.template config.json
```

Edit `config.json` and set your API key:

```json
{
  "llm_config": {
    "api_key": "sk-your-actual-api-key-here",
    "api_base": "https://api.openai.com/v1",
    "model": "gpt-4o"
  }
}
```

### Step 3: Create Directories

```bash
mkdir papers
mkdir -p outputs/json outputs/csv
```

### Step 4: Configure Claude Desktop

Find the config file:

- **Windows**: `%APPDATA%\Claude\claude_desktop_config.json`
- **macOS**: `~/Library/Application Support/Claude/claude_desktop_config.json`

If the file does not exist, create it. Add:

```json
{
  "mcpServers": {
    "paper-extraction": {
      "command": "python",
      "args": ["<full-path-to>/paper-extraction-MCP/server.py"],
      "cwd": "<full-path-to>/paper-extraction-MCP"
    }
  }
}
```

**Important**:
- Replace `<full-path-to>` with your actual path
- Use forward slashes `/` or double backslashes `\\` on Windows
- Avoid paths with special characters if possible

### Step 5: Restart Claude Desktop

Fully quit Claude Desktop (not minimize), then reopen it.

## Verify Setup

In Claude Desktop, you should see the "paper-extraction" server listed. Try:

```
List the PDF papers available for extraction.
```

If configured correctly, Claude will call the MCP tool and return results.

## Usage Examples

### List PDFs

```
Show me all PDF files in the papers directory.
```

### Extract a Single Paper

```
Extract information from "my_paper.pdf".
```

### Extract All Papers

```
Extract all papers and generate a summary report.
```

### View Results

```
Show me the detailed extraction result for "my_paper".
```

## Troubleshooting

### MCP Server Not Visible

1. Check the config file path and JSON syntax
2. Test manually: `python server.py`
3. Check Claude Desktop logs:
   - Windows: `%APPDATA%\Claude\logs\`
   - macOS: `~/Library/Logs/Claude/`

### API Call Fails

1. Verify your API key in `config.json`
2. Test network connectivity
3. Check API account balance

### Empty Extraction

1. Ensure the PDF contains selectable text (not scanned images)
2. Try opening the PDF and copying text to verify

## Advanced Configuration

### Custom Extraction Prompt

Edit `extraction_prompt` in `config.json` to define your own fields and categories. See the [Adapting to Other Domains](README.md#-adapting-to-other-domains) section in README.

### Model Parameters

```json
{
  "llm_config": {
    "model": "gpt-4o",
    "temperature": 0,
    "api_base": "https://api.openai.com/v1"
  }
}
```

### Using Other API Providers

Any OpenAI-compatible endpoint works. Just change `api_base`:

```json
{
  "llm_config": {
    "api_base": "https://your-provider.com/v1"
  }
}
```

## Security Notes

- `config.json` is gitignored — your API key stays local
- Never share or commit your API key
- Monitor your API usage to avoid unexpected charges
