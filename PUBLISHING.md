# Publishing Checklist

Repository: `antigravity-protocol`  
Owner: `Error404-uv`  
Homepage: `https://error404-uv.github.io/antigravity-protocol/`

## GitHub metadata

**Description**

> Unofficial protocol explorer and decoder for Google Antigravity's agent engine: 2,882 messages, 356 enums, 662 RPCs.

**Topics**

`antigravity`, `protobuf`, `protocol`, `reverse-engineering`, `ai-agent`, `vscode`, `connect-rpc`, `security-research`, `developer-tools`

**Social preview**

Use `docs/assets/explorer.png`.

## Commands

```bash
cd /path/to/antigravity-protocol

# Create the public repository and push the clean single-commit history.
gh repo create Error404-uv/antigravity-protocol \
  --public \
  --source=. \
  --remote=origin \
  --push

# Set the homepage, description, and topics.
gh repo edit Error404-uv/antigravity-protocol \
  --description "Unofficial protocol explorer and decoder for Google Antigravity's agent engine: 2,882 messages, 356 enums, 662 RPCs." \
  --homepage "https://error404-uv.github.io/antigravity-protocol/" \
  --add-topic antigravity \
  --add-topic protobuf \
  --add-topic protocol \
  --add-topic reverse-engineering \
  --add-topic ai-agent \
  --add-topic vscode \
  --add-topic connect-rpc \
  --add-topic security-research \
  --add-topic developer-tools

# Push the release tag as well.
git push --tags

# Enable GitHub Pages with GitHub Actions as the source in repository settings,
# then run the Pages workflow once.
gh workflow run pages.yml
```

The live URL is not active until the repository is pushed and Pages is enabled.
