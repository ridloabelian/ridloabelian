#!/usr/bin/env python3
"""Categorize uncategorized GitHub starred repositories into ridloabelian's 16 Star Lists."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

GRAPHQL_ENDPOINT = "https://api.github.com/graphql"
USER_AGENT = "ridloabelian-star-categorizer/1.0"
BATCH_SIZE = 25

LIST_DESCRIPTIONS: dict[str, str] = {
    "ai-agents-coding-assistants": "Agentic coding CLIs (Antigravity, Claude Code, Gemini CLI, OpenCode), multi-agent harnesses (ADK, A2A, Gastown, AutoSwarm) & autonomous runtimes",
    "mcp-servers-agent-skills": "Model Context Protocol (MCP) servers, reusable engineering & UI design skills (agent-skills, stitch-skills, unslop), & system prompt libraries",
    "llms-local-inference-rag": "Local LLM engines (llama.cpp, MLX, Ollama, OpenVINO), Jev/System-1 decision models, AI gateways & vector/graph RAG",
    "creative-multimodal-ai": "Whisper/TTS dubbing, Web Audio & music synthesis (Tone.js, librosa), ComfyUI diffusion, image restoration (Real-ESRGAN, rembg) & creative studios",
    "motion-graphics-video-3d": "Code-driven video & motion studios (Remotion, HyperFrames, Manim, Motion Canvas, GSAP, Lottie, FFmpeg, EffectCraft) & Blender/Godot 3D engines",
    "business-fintech-career": "Open-source ERP, CRM & billing SaaS (Odoo, Twenty, Hyperswitch, Lago, Documenso, AFFiNE), WhatsApp Cloud API, paid-media ops & career tools",
    "quant-trading-markets-web3": "Algorithmic & agentic trading engines (Freqtrade, NautilusTrader, Kronos), IDX/stock & macro intelligence, TradingView APIs & Bitcoin/DeFi",
    "cybersecurity-osint-red-team": "Autonomous pentesting & bug-hunting agents, AI code/skill security scanners (Mantis, SkillSpector), OSINT engines, Nuclei & red-team payloads",
    "reverse-engineering-binary-analysis": "Agentic reverse engineering (REA, GhidraMCP, ida-pro-mcp), decompilers & debuggers (Ghidra, Frida, radare2, rizin, x64dbg, ImHex, jadx, angr)",
    "devops-cloud-self-hosted": "Cloudflare Workers/D1/R2 edge apps, Docker & PaaS (Dokploy, Arcane), observability, mail servers & self-hosted homelabs",
    "awesome-lists-resources": "Curated developer directories, engineering roadmaps, system design handbooks, free LLM/cloud tiers & open-source books",
    "automation-bots-growth": "AI browser automation (Skyvern, Stagehand, Playwright), multi-channel publishing, growth/ads intelligence & web scrapers",
    "os-utilities-macos-mobile": "macOS utilities & launchers, Android cloud/remote control (scrcpy, redroid), computer-use sandboxes & cross-device tools",
    "modern-web-dev-ui-design": "Modern React/Next.js SaaS stacks, AI UI builders, Three.js/Babylon.js/WebGL renderers, Canvas/SVG animation engines & design systems",
    "devtools-cli-terminal": "High-performance editors (Zed), agent terminals (cmux, Oh My Posh), Git & codebase search (tgrep), DB/API clients & CLI workflows",
    "data-science-ml-foundations": "Data manipulation libraries, statistical computing, mathematical modeling, GPU training orchestration & ML foundations",
}

OVERRIDES: dict[str, str] = {
    "homieyangg/muse-auto-approve": "automation-bots-growth",
    "markmini1234/ARTEX-Ultra": "cybersecurity-osint-red-team",
    "kimtaeyoon83/mcp-server-youtube-transcript": "mcp-servers-agent-skills",
    "EnriqueKhai/JaneStreetETC22": "quant-trading-markets-web3",
    "Aran404/SpotAPI": "automation-bots-growth",
    "ViceVerse-cz/Serein": "os-utilities-macos-mobile",
    "Tracer-Cloud/opensre": "devops-cloud-self-hosted",
    "XiaoYouChR/Ghost-Downloader-3": "os-utilities-macos-mobile",
    "thareekanvar/replyloom": "business-fintech-career",
    "hieunc229/mailflare": "devops-cloud-self-hosted",
    "gylive/google-ultra": "automation-bots-growth",
    "mmdoctor/google-pro-helper": "automation-bots-growth",
    "tradingview/lightweight-charts": "quant-trading-markets-web3",
    "hrydgard/ppsspp": "os-utilities-macos-mobile",
    "gmkurtzer/ginux": "os-utilities-macos-mobile",
    "nodejs/node": "devtools-cli-terminal",
    "we-promise/sure": "business-fintech-career",
    "boykopovar/AnyPS5": "os-utilities-macos-mobile",
    "anefzaoui/misterdownloadmanager": "os-utilities-macos-mobile",
    "remoteintech/remote-jobs": "business-fintech-career",
    "Jakeschincariol/founder-skill": "business-fintech-career",
    "siddharthvaddem/openscreen": "motion-graphics-video-3d",
    "CapSoftware/Cap": "motion-graphics-video-3d",
    "InukaAsith/TwinDesk": "os-utilities-macos-mobile",
    "getfider/fider": "business-fintech-career",
    "freescout-help-desk/freescout": "business-fintech-career",
    "growthbook/growthbook": "business-fintech-career",
    "solidtime-io/solidtime": "business-fintech-career",
    "teableio/teable": "business-fintech-career",
    "juspay/hyperswitch": "business-fintech-career",
    "ellite/Wallos": "business-fintech-career",
    "akaunting/akaunting": "business-fintech-career",
    "kortix-ai/CompanyOS": "business-fintech-career",
    "dittofeed/dittofeed": "business-fintech-career",
    "dubinc/dub.link": "business-fintech-career",
    "keygen-sh/keygen-api": "business-fintech-career",
    "getlago/lago": "business-fintech-career",
    "ridloabelian/awesome-one-person-company": "awesome-lists-resources",
    "formbricks/formbricks": "business-fintech-career",
    "umami-software/umami": "devops-cloud-self-hosted",
    "invoiceninja/invoiceninja": "business-fintech-career",
    "polarsource/polar": "business-fintech-career",
    "documenso/documenso": "business-fintech-career",
    "twentyhq/twenty": "business-fintech-career",
    "net-merge/net-merge": "os-utilities-macos-mobile",
    "lbjlaq/Antigravity-Manager": "ai-agents-coding-assistants",
    "TaobotX11/nusacoin": "quant-trading-markets-web3",
    "bitcoin/bitcoin": "quant-trading-markets-web3",
    "raymondchins/Bridgeplay": "os-utilities-macos-mobile",
    "pierpaolo28/Awesome-FDE-Roadmap": "awesome-lists-resources",
    "Jakeschincariol/day-trader-skill": "quant-trading-markets-web3",
    "raymondchins/tokengratis-id": "awesome-lists-resources",
    "shiyu-coder/Kronos": "quant-trading-markets-web3",
    "0xrsydn/idx-cli": "quant-trading-markets-web3",
    "google-research/harness2": "ai-agents-coding-assistants",
    "12britz/awesome-free-models": "awesome-lists-resources",
    "nejib1/Free-LLM": "awesome-lists-resources",
    "open-free-llm-api/awesome-freellm-apis": "awesome-lists-resources",
    "iamlukethedev/Claw3D": "modern-web-dev-ui-design",
    "freqtrade/freqtrade": "quant-trading-markets-web3",
    "hugoguerrap/crypto-claude-desk": "quant-trading-markets-web3",
    "coinpaprika/dexpaprika-mcp": "quant-trading-markets-web3",
    "hirotomasato/dramsi": "creative-multimodal-ai",
    "hirotomasato/openlab": "automation-bots-growth",
    "hirotomasato/qoder-creator": "automation-bots-growth",
    "hirotomasato/pelerproxy": "automation-bots-growth",
    "hirotomasato/autoclawpi": "llms-local-inference-rag",
    "hirotomasato/harbor": "automation-bots-growth",
    "hirotomasato/unifarm": "automation-bots-growth",
    "hirotomasato/msplayiptv": "automation-bots-growth",
    "hirotomasato/sportku": "automation-bots-growth",
    "hirotomasato/Qwenpi": "llms-local-inference-rag",
    "hirotomasato/duckapi": "llms-local-inference-rag",
    "hirotomasato/scbz": "business-fintech-career",
    "hirotomasato/hiroto": "ai-agents-coding-assistants",
    "hirotomasato/yowes": "ai-agents-coding-assistants",
    "storytold/craft-repo-status-app": "devtools-cli-terminal",
    "storytold/craft-libs": "devtools-cli-terminal",
    "storytold/craft-launcher": "os-utilities-macos-mobile",
    "storytold/craft-fonts": "creative-multimodal-ai",
    "storytold/artcraft-services": "modern-web-dev-ui-design",
    "storytold/gridcraft": "business-fintech-career",
    "storytold/wordcraft": "os-utilities-macos-mobile",
    "storytold/pdfcraft": "os-utilities-macos-mobile",
    "storytold/deckcraft": "creative-multimodal-ai",
    "storytold/cadcraft": "motion-graphics-video-3d",
    "rvdleun/onoffice": "modern-web-dev-ui-design",
    "mrzh7/scam-with-your-friends-web": "modern-web-dev-ui-design",
    "NandhaKishorM/vegaml": "llms-local-inference-rag",
    "robbietilton/Compositor": "motion-graphics-video-3d",
    "wuzzstoreservice/muse-proxy": "llms-local-inference-rag",
    "Mathieu2301/TradingView-API": "quant-trading-markets-web3",
    "amirsohail100/Market-Economic-Predictor-App": "quant-trading-markets-web3",
    "snowfluke/sentimeter": "quant-trading-markets-web3",
    "snowfluke/paperium": "quant-trading-markets-web3",
    "NeaByteLab/IDX-API": "quant-trading-markets-web3",
    "FutureisinPast/antigravity-conversation-fix": "ai-agents-coding-assistants",
    "fulldiagnose/antigravity-fixer": "ai-agents-coding-assistants",
    "gokapso/whatsapp-spend-tracker": "business-fintech-career",
    "gokapso/whatsapp-broadcasts-example": "automation-bots-growth",
    "gokapso/whatsapp-cloud-api-js": "business-fintech-career",
    "gokapso/whatsapp-cloud-inbox": "business-fintech-career",
    "gokapso/flowso": "devtools-cli-terminal",
    "gokapso/kapso-workflows": "automation-bots-growth",
    "gokapso/chat": "devtools-cli-terminal",
    "gokapso/chat-sdk-adapter": "devtools-cli-terminal",
    "Decentralised-AI/CL4R1T4S-SYSTEM-PROMPT-TRANSPARENCY-FOR-ALL": "llms-local-inference-rag",
    "jimmylpx/telemarketbot": "business-fintech-career",
    "aurora-develop/Duck2api": "llms-local-inference-rag",
    "aurorax-neo/chat2api": "llms-local-inference-rag",
    "lanqian528/chat2api": "llms-local-inference-rag",
    "liuw1535/antigravity2api-nodejs": "llms-local-inference-rag",
    "znlsl/Antigravity2Api": "llms-local-inference-rag",
    "Quorinex/Freebuff2API": "llms-local-inference-rag",
    "vinnylarouge/jevlike": "llms-local-inference-rag",
    "pablostanley/yoinks": "creative-multimodal-ai",
    "ashemag/human-atlas": "modern-web-dev-ui-design",
    "anthropics/financial-services": "quant-trading-markets-web3",
    "paperless-ngx/paperless-ngx": "devops-cloud-self-hosted",
    "higgsfield-ai/higgsfield": "data-science-ml-foundations",
    "Open-Dev-Society/OpenStock": "quant-trading-markets-web3",
    "melgarafael/DeskcommCRM": "business-fintech-career",
    "rafiindistira/Atria-bot": "automation-bots-growth",
    "zahirnurdin1/atriagen": "automation-bots-growth",
    "herliansyah/9router-auto-free": "automation-bots-growth",
    "permissionlesstech/bitchat": "os-utilities-macos-mobile",
    "genspark-ai/genoffice": "business-fintech-career",
    "ente/ente": "devops-cloud-self-hosted",
    "gorhill/uBlock": "cybersecurity-osint-red-team",
    "jihe520/MathModelAgent": "data-science-ml-foundations",
    "p1neappleXpress/OpenFlux": "cybersecurity-osint-red-team",
    "AppFlowy-IO/AppFlowy": "business-fintech-career",
    "TryGhost/Ghost": "modern-web-dev-ui-design",
    "calcom/cal.diy": "business-fintech-career",
    "papermark/papermark": "business-fintech-career",
    "reactive-resume/reactive-resume": "business-fintech-career",
    "ZhuLinsen/daily_stock_analysis": "quant-trading-markets-web3",
    "virattt/ai-hedge-fund": "quant-trading-markets-web3",
    "Suwayomi/Suwayomi-Server": "os-utilities-macos-mobile",
    "imputnet/cobalt": "creative-multimodal-ai",
    "iptv-org/iptv": "awesome-lists-resources",
    "freeCodeCamp/freeCodeCamp": "awesome-lists-resources",
    "EbookFoundation/free-programming-books": "awesome-lists-resources",
    "nilbuild/developer-roadmap": "awesome-lists-resources",
    "cporter202/apis-that-find-your-next-clients": "awesome-lists-resources",
    "Anil-matcha/awesome-muse-connectors": "awesome-lists-resources",
    "frankxai/awesome-motion-design-agent-skills": "awesome-lists-resources",
    "reacher-z/Awesome-REA": "reverse-engineering-binary-analysis",
    "aicodeking/leanrea": "reverse-engineering-binary-analysis",
    "morluto/rea": "reverse-engineering-binary-analysis",
    "LaurieWired/GhidraMCP": "reverse-engineering-binary-analysis",
    "MG1937/ASC": "reverse-engineering-binary-analysis",
    "openRin/Rin": "devops-cloud-self-hosted",
    "miantiao-me/Sink": "devops-cloud-self-hosted",
    "modelcontextprotocol/servers": "mcp-servers-agent-skills",
    "godotengine/godot": "motion-graphics-video-3d",
    "konvajs/konva": "modern-web-dev-ui-design",
    "ManimCommunity/manim": "motion-graphics-video-3d",
    "motion-canvas/motion-canvas": "motion-graphics-video-3d",
    "google-gemini/gemini-fullstack-langgraph-quickstart": "ai-agents-coding-assistants",
    "google-gemini/gemini-skills": "mcp-servers-agent-skills",
    "google-gemini/gemini-cli": "ai-agents-coding-assistants",
    "melroy89/baremetal-os": "os-utilities-macos-mobile",
    "alesha-pro/llm.asm": "llms-local-inference-rag",
    "toeverything/AFFiNE": "business-fintech-career",
    "BCUninstaller/Bulk-Crap-Uninstaller": "os-utilities-macos-mobile",
    "ridloabelian/waflare": "ai-agents-coding-assistants",
    "Ebony-Vinyl/dsh-our-free-model": "llms-local-inference-rag",
    "crhywun/g1-acq": "automation-bots-growth",
    "duwqijlk/muse-protocol": "automation-bots-growth",
    "ancisaltylayty/2d-in-3d-animation-agent": "motion-graphics-video-3d",
    "havenicec/google-qr-sms-helper": "automation-bots-growth",
    "fleetbase/fleetbase": "business-fintech-career",
    "omnara-ai/omnara": "ai-agents-coding-assistants",
    "leepokai/Codync": "ai-agents-coding-assistants",
    "sheprd-labs/sheprd": "ai-agents-coding-assistants",
    "JanDeDobbeleer/oh-my-posh": "devtools-cli-terminal",
    "elie222/rakazo": "ai-agents-coding-assistants",
    "Orkas-AI/Orkas": "ai-agents-coding-assistants",
    "manaflow-ai/cmux": "devtools-cli-terminal",
    "plastic-labs/honcho": "llms-local-inference-rag",
    "NationalSecurityAgency/ghidra": "reverse-engineering-binary-analysis",
    "mrexodia/ida-pro-mcp": "reverse-engineering-binary-analysis",
    "skylot/jadx": "reverse-engineering-binary-analysis",
    "iBotPeaches/Apktool": "reverse-engineering-binary-analysis",
    "frida/frida": "reverse-engineering-binary-analysis",
    "icsharpcode/ILSpy": "reverse-engineering-binary-analysis",
    "radareorg/radare2": "reverse-engineering-binary-analysis",
    "x64dbg/x64dbg": "reverse-engineering-binary-analysis",
    "WerWolv/ImHex": "reverse-engineering-binary-analysis",
    "angr/angr": "reverse-engineering-binary-analysis",
    "dnSpyEx/dnSpy": "reverse-engineering-binary-analysis",
    "rizinorg/rizin": "reverse-engineering-binary-analysis",
    "EpicGames/raddebugger": "reverse-engineering-binary-analysis",
    "zhuyansen/awesome-ai-reverse-engineering": "reverse-engineering-binary-analysis",
    "morluto/awesome-reverse-engineering": "reverse-engineering-binary-analysis",
    "TkgJamuKeliling/bulk-key-harvester": "automation-bots-growth",
    "xikhar/papercraft": "motion-graphics-video-3d",
    "danielgatis/rembg": "creative-multimodal-ai",
    "crmne/zapfast": "os-utilities-macos-mobile",
    "lucasapolinarioo/zapfast-plus": "os-utilities-macos-mobile",
    "huilang-me/CF-Server-Monitor": "devops-cloud-self-hosted",
    "screenpipe/screenpipe": "ai-agents-coding-assistants",
    "wici-ai/inferssd": "llms-local-inference-rag",
    "Tonejs/Tone.js": "creative-multimodal-ai",
    "patch-gg/pixelfx": "motion-graphics-video-3d",
    "yihui-dev/awesome-opus5-5-videos": "awesome-lists-resources",
    "huytieu/COG-second-brain": "ai-agents-coding-assistants",
    "Alchemist0823/three.quarks": "modern-web-dev-ui-design",
    "WordPress/openverse": "creative-multimodal-ai",
    "librosa/librosa": "creative-multimodal-ai",
    "edison-land/paragravity": "ai-agents-coding-assistants",
    "public-apis/public-apis": "awesome-lists-resources",
    "openwrt/openwrt": "devops-cloud-self-hosted",
    "Lakr233/vphone-cli": "os-utilities-macos-mobile",
    "AprilNEA/OpenLogi": "os-utilities-macos-mobile",
    "Raphire/Win11Debloat": "os-utilities-macos-mobile",
    "massgravel/Microsoft-Activation-Scripts": "os-utilities-macos-mobile",
    "ovexro/dockpanel": "devops-cloud-self-hosted",
    "Osmantic/ODS": "llms-local-inference-rag",
    "zakirkun/deep-eye": "llms-local-inference-rag",
    "trefeon/agentrouter-spoof-proxy": "llms-local-inference-rag",
    "Atlas-OS/Atlas": "os-utilities-macos-mobile",
    "majd/ipatool": "os-utilities-macos-mobile",
    "affaan-m/ECC": "ai-agents-coding-assistants",
    "mvanhorn/last30days-skill": "mcp-servers-agent-skills",
    "moeru-ai/airi": "creative-multimodal-ai",
    "JCodesMore/ai-website-cloner-template": "modern-web-dev-ui-design",
    "Kaliiiiiiiiii-Vinyzu/patchright": "automation-bots-growth",
    "CloakHQ/CloakBrowser": "automation-bots-growth",
    "jo-inc/camofox-browser": "automation-bots-growth",
    "h4ckf0r0day/obscura": "automation-bots-growth",
    "donutbrowser/donutbrowser": "automation-bots-growth",
    "pinchtab/pinchtab": "automation-bots-growth",
    "QuantumNous/new-api": "llms-local-inference-rag",
    "trefeon/freebucks-proxy": "llms-local-inference-rag",
    "langchain-ai/langgraph": "ai-agents-coding-assistants",
    "MervinPraison/PraisonAI": "ai-agents-coding-assistants",
    "openinterpreter/openinterpreter": "ai-agents-coding-assistants",
    "lsdefine/GenericAgent": "ai-agents-coding-assistants",
    "holaboss-ai/holaOS": "ai-agents-coding-assistants",
    "Aryan-Pardeshi/hermes-antigravity-provider": "ai-agents-coding-assistants",
    "elder-plinius/CL4R1T4S": "mcp-servers-agent-skills",
    "x1xhlol/system-prompts-and-models-of-ai-tools": "mcp-servers-agent-skills",
    "obra/superpowers": "mcp-servers-agent-skills",
    "oss-invisible/playwright_mcp": "mcp-servers-agent-skills",
    "vnstock-hq/antigravity-cli-telegram": "automation-bots-growth",
    "dgtlmoon/changedetection.io": "automation-bots-growth",
    "omkarcloud/google-maps-scraper": "automation-bots-growth",
    "daijro/camoufox": "automation-bots-growth",
    "browseros-ai/BrowserOS": "automation-bots-growth",
    "bpmforbusiness/gcp-ai-labs-30-days": "awesome-lists-resources",
    "Genymobile/scrcpy": "os-utilities-macos-mobile",
    "immich-app/immich": "devops-cloud-self-hosted",
    "ahmedkhaleel2004/gitdiagram": "devtools-cli-terminal",
    "Infinitay/Unlisted-YouTube-Video-Finder": "automation-bots-growth",
    "thefr0gg/unlisted": "automation-bots-growth",
    "Wasdubya/x64dbgMCP": "reverse-engineering-binary-analysis",
    "rossark0/rossark-motion-skill": "motion-graphics-video-3d",
    "199-biotechnologies/motion-dev-animations-skill": "motion-graphics-video-3d",
    "pascalorg/editor": "modern-web-dev-ui-design",
    "vitali87/code-graph-rag": "llms-local-inference-rag",
    "microsoft/tgrep": "devtools-cli-terminal",
    "microsoft/playwright-mcp": "mcp-servers-agent-skills",
    "tw93/Mole": "os-utilities-macos-mobile",
    "ExTV/Podroid": "os-utilities-macos-mobile",
    "localsend/localsend": "os-utilities-macos-mobile",
    "NiazMorshed2007/reanimate": "motion-graphics-video-3d",
    "HKUDS/Vibe-Trading": "quant-trading-markets-web3",
    "techjanitor/botmaker": "mcp-servers-agent-skills",
    "vibe-motion/skills": "motion-graphics-video-3d",
    "pyang5166/gbro-collage-broll": "motion-graphics-video-3d",
    "lipku/LiveTalking": "creative-multimodal-ai",
    "google/magika": "reverse-engineering-binary-analysis",
    "egoist/mygo": "devtools-cli-terminal",
    "alesha-pro/inference-optimization-playbook": "llms-local-inference-rag",
    "alesha-pro/agents-best-practices": "mcp-servers-agent-skills",
    "firecrawl/firecrawl-mcp-server": "mcp-servers-agent-skills",
    "google/mcp-security": "cybersecurity-osint-red-team",
    "gemini-cli-extensions/workspace": "mcp-servers-agent-skills",
    "LangerSword/hermes-igni": "ai-agents-coding-assistants",
    "gary23w/f-ck_data_brokers": "cybersecurity-osint-red-team",
    "promptfoo/promptfoo": "llms-local-inference-rag",
    "ctresb/hardware-design-toolkit": "mcp-servers-agent-skills",
    "Copperpour/Copperpour": "mcp-servers-agent-skills",
    "antares-io-C/ltspice-llm": "devtools-cli-terminal",
    "YutingXu/waffle-eda": "devtools-cli-terminal",
    "tscircuit/tscircuit": "devtools-cli-terminal",
    "smartworldarafath/Google_Antigravity_Plugins": "mcp-servers-agent-skills",
    "docker/docker-agent": "ai-agents-coding-assistants",
    "unbrowse-ai/unbrowse": "automation-bots-growth",
    "unicodef1wn/grokbot-field-notes": "mcp-servers-agent-skills",
    "eze-is/web-access": "mcp-servers-agent-skills",
    "rome-os/rome": "ai-agents-coding-assistants",
    "b-nnett/grok-bot-0.18-reconstructed": "ai-agents-coding-assistants",
    "jeremy-prt/bloub": "modern-web-dev-ui-design",
    "sam70361/aora-bot": "modern-web-dev-ui-design",
    "ax-llm/ax": "llms-local-inference-rag",
    "n8n-io/nod": "ai-agents-coding-assistants",
    "bendlang/bend": "devtools-cli-terminal",
    "elidickinson/afield": "devtools-cli-terminal",
    "Mz1-rc/mz_automanga": "creative-multimodal-ai",
    "championswimmer/pi-faster": "ai-agents-coding-assistants",
    "seira-bot/seira": "ai-agents-coding-assistants",
    "ZSeven-W/openpencil": "modern-web-dev-ui-design",
    "Usagi-org/ai-goofish-monitor": "automation-bots-growth",
    "libracoder/kiri": "devops-cloud-self-hosted",
    "XiaomingX/ai-money-maker-handbook": "awesome-lists-resources",
    "LearningCircuit/local-deep-research": "llms-local-inference-rag",
    "black-forest-labs/flux2": "creative-multimodal-ai",
    "hexgrad/kokoro": "creative-multimodal-ai",
    "souzatharsis/podcastfy": "creative-multimodal-ai",
    "langchain-ai/social-media-agent": "automation-bots-growth",
    "hacksider/Deep-Live-Cam": "creative-multimodal-ai",
    "moltis-org/moltis": "ai-agents-coding-assistants",
    "aliasmode/aliasmode": "automation-bots-growth",
    "openenv/OpenEnv": "data-science-ml-foundations",
    "ni554n/truecallerjs_bot": "cybersecurity-osint-red-team",
    "tulir/whatsmeow": "cybersecurity-osint-red-team",
    "google/libphonenumber": "cybersecurity-osint-red-team",
    "nyaruka/phonenumbers": "cybersecurity-osint-red-team",
    "daviddrysdale/python-phonenumbers": "cybersecurity-osint-red-team",
    "vinta/awesome-python": "awesome-lists-resources",
    "Niko1221/Strata": "llms-local-inference-rag",
    "unslothai/unsloth": "llms-local-inference-rag",
    "cheipstudio-cmyk/cheip-os": "os-utilities-macos-mobile",
    "oxidezap/whatsapp-rust": "automation-bots-growth",
    "alvintnw/news-intelligence-digest": "automation-bots-growth",
    "lucasgrow/social-media-agent": "automation-bots-growth",
    "pipixia-labs/open-creative-agent": "creative-multimodal-ai",
    "lidge-ai/ima2-gen": "creative-multimodal-ai",
    "fav-devs/stencil": "creative-multimodal-ai",
    "lumizone/postsider": "automation-bots-growth",
    "brudex/hype-engine": "automation-bots-growth",
    "dizzyx/daily-social-report": "automation-bots-growth",
    "Novada-proxy/novada-hermes-plugin": "mcp-servers-agent-skills",
    "Lil-Clanky/polytropos": "llms-local-inference-rag",
    "1276486/ZERO-X-Bypass-Jailbreak": "cybersecurity-osint-red-team",
    "AZeC4/TelegramGroup": "awesome-lists-resources",
    "JenkinWoo/sheeridVerify": "automation-bots-growth",
    "googleworkspace/cli": "devtools-cli-terminal",
    "trefeon/pi-freeflow": "llms-local-inference-rag",
    "mrexodia/toilet-pi": "ai-agents-coding-assistants",
    "pollen-robotics/microduck": "data-science-ml-foundations",
    "jesdga95/basalt": "llms-local-inference-rag",
    "DrCintas/quantum-safe": "cybersecurity-osint-red-team",
    "shengshu-ai/Vidu-S3": "motion-graphics-video-3d",
    "arduino/arduino-ide": "devtools-cli-terminal",
    "opencv/opencv": "data-science-ml-foundations",
    "SakanaAI/ShinkaEvolve": "ai-agents-coding-assistants",
    "PrimeIntellect-ai/verifiers": "data-science-ml-foundations",
    "jackwener/OpenCLI": "automation-bots-growth",
    "openJiuwen-ai/agent-security": "cybersecurity-osint-red-team",
    "GoogleChrome/modern-web-guidance": "mcp-servers-agent-skills",
    "google-ai-edge/mediapipe": "data-science-ml-foundations",
    "IslamHouse-API/multilingual-quran-hadith-islamic-content-database-api-hub": "awesome-lists-resources",
    "ShinMegamiBoson/lookatmyquant": "llms-local-inference-rag",
    "komako-workshop/stringers": "mcp-servers-agent-skills",
    "gotgenes/pi-anthropic-auth": "ai-agents-coding-assistants",
    "jaxxchen003/muse-use-cases": "awesome-lists-resources",
    "Frio99/muse-ugc-skills": "mcp-servers-agent-skills",
    "xikhar/playbanana3": "motion-graphics-video-3d",
    "Anionex/banana-slides": "creative-multimodal-ai",
    "gavrielc/Nano-PDF": "creative-multimodal-ai",
    "boona13/image-extender": "creative-multimodal-ai",
    "fitchmultz/pi-oracle": "ai-agents-coding-assistants",
    "Gybra/pi-whatsapp": "ai-agents-coding-assistants",
    "yxssxn/skilluminati": "ai-agents-coding-assistants",
    "Santrionlinecom/hermes-android-pilot": "ai-agents-coding-assistants",
    "jungwoos/hermes-plugin-face": "ai-agents-coding-assistants",
    "ethanplusai/sellbird": "automation-bots-growth",
    "elastic/elasticsearch": "devops-cloud-self-hosted",
    "supercorp-ai/supercov": "ai-agents-coding-assistants",
    "sarvarbekabdupattoyev/dictator-win": "ai-agents-coding-assistants",
    "roborick/hermes-vault-memory": "ai-agents-coding-assistants",
    "alchaincyf/huashu-douyin-kit": "mcp-servers-agent-skills",
    "shariqriazz/pi-power-pack": "ai-agents-coding-assistants",
    "yixin2021/pi-desktop": "ai-agents-coding-assistants",
    "Mnstanchev/pi-codemode-kit": "ai-agents-coding-assistants",
    "krishnanunnir/tandem": "ai-agents-coding-assistants",
    "PathOfBuildingCommunity/PathOfBuilding-PoE2": "os-utilities-macos-mobile",
    "redox-os/redox": "os-utilities-macos-mobile",
    "asterinas/asterinas": "os-utilities-macos-mobile",
    "theseus-os/Theseus": "os-utilities-macos-mobile",
    "conorbronsdon/avoid-ai-writing": "mcp-servers-agent-skills",
    "Ray-lea/Argus": "os-utilities-macos-mobile",
    "Koimsurai/Arke": "os-utilities-macos-mobile",
    "nextcloud/server": "devops-cloud-self-hosted",
    "IST-DASLab/GSQ": "llms-local-inference-rag",
    "IST-DASLab/RCO": "llms-local-inference-rag",
    "openai/plugins": "mcp-servers-agent-skills",
    "openai/shap-e": "motion-graphics-video-3d",
    "openai/openai-fm": "creative-multimodal-ai",
    "spin311/epic-free-games-claim": "automation-bots-growth",
    "MehaanM/Operation-Phantom32": "cybersecurity-osint-red-team",
    "ACE-Music/ACE-Music-V1-Flash": "creative-multimodal-ai",
    "QwenLM/Qwen-SVG": "creative-multimodal-ai",
    "qbittorrent/qBittorrent": "os-utilities-macos-mobile",
    "zaproxy/zaproxy": "cybersecurity-osint-red-team",
    "jxnl/personal-monorepo-template": "mcp-servers-agent-skills",
    "567-labs/instructor": "llms-local-inference-rag",
    "itsflownium/mercury-hermes-rust-rewrite": "ai-agents-coding-assistants",
    "kelvinkn17/skills": "motion-graphics-video-3d",
    "rive-app/rive-wasm": "motion-graphics-video-3d",
    "gemini-cli-extensions/ralph": "ai-agents-coding-assistants",
    "xikhar/terrabanana": "motion-graphics-video-3d",
    "HisMax/RedInk": "creative-multimodal-ai",
    "ds-kimi/keytremor": "cybersecurity-osint-red-team",
    "farion1231/cc-switch": "ai-agents-coding-assistants",
    "Continuum-AI-Corp/OrcaRouter-Lite": "llms-local-inference-rag",
    "lymvista/DeskDive": "ai-agents-coding-assistants",
    "karpathy/nanochat": "llms-local-inference-rag",
    "succinctlabs/sp1": "quant-trading-markets-web3",
    "firstcontributions/first-contributions": "awesome-lists-resources",
    "Lemxy/WinRust": "os-utilities-macos-mobile",
    "344ts/pojia": "cybersecurity-osint-red-team",
    "xiaoku6/dsh-armor-gen5": "cybersecurity-osint-red-team",
    "Bailan766/wb-armor": "cybersecurity-osint-red-team",
    "wubing733-prog/agent-pojia": "mcp-servers-agent-skills",
    "ninetyhe-90/de-armor": "cybersecurity-osint-red-team",
    "gsjz20/pojia-ai": "cybersecurity-osint-red-team",
    "prettier/prettier": "devtools-cli-terminal",
    "Anjok07/ultimatevocalremovergui": "creative-multimodal-ai",
    "nomadkaraoke/python-audio-separator": "creative-multimodal-ai",
    "sonic-pi-net/sonic-pi": "creative-multimodal-ai",
    "VCVRack/Rack": "creative-multimodal-ai",
    "surge-synthesizer/surge": "creative-multimodal-ai",
    "mtytel/vital": "creative-multimodal-ai",
    "LMMS/lmms": "creative-multimodal-ai",
    "hydrogen-music/hydrogen": "creative-multimodal-ai",
    "milkytracker/MilkyTracker": "creative-multimodal-ai",
    "mixxxdj/mixxx": "creative-multimodal-ai",
    "audacity/audacity": "creative-multimodal-ai",
    "Ardour/ardour": "creative-multimodal-ai",
    "spotify/basic-pitch": "creative-multimodal-ai",
    "spotify/pedalboard": "creative-multimodal-ai",
    "MTG/essentia": "creative-multimodal-ai",
    "musescore/MuseScore": "creative-multimodal-ai",
    "juce-framework/JUCE": "creative-multimodal-ai",
    "qybaihe/botark": "ai-agents-coding-assistants",
    "nickvasilescu/os1-her": "ai-agents-coding-assistants",
    "iamsupersocks/grokbot-hermes-bridge": "mcp-servers-agent-skills",
}


def resolve_token() -> str:
    """Resolve a GitHub token with user list scopes from env or gh CLI."""
    token = (os.environ.get("STAR_LISTS_PAT") or os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or "").strip()
    if token:
        return token
    try:
        output = subprocess.check_output(
            ["gh", "auth", "token"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        if output:
            return output
    except (OSError, subprocess.CalledProcessError):
        pass
    raise RuntimeError("No GitHub token available via STAR_LISTS_PAT, GITHUB_TOKEN, GH_TOKEN, or gh auth token.")


def graphql(token: str, query: str, variables: dict | None = None) -> dict:
    """Execute a GitHub GraphQL request with retries on transient 5xx/network errors."""
    payload = json.dumps({"query": query, "variables": variables or {}}).encode("utf-8")
    max_attempts = 6
    for attempt in range(max_attempts):
        req = urllib.request.Request(
            GRAPHQL_ENDPOINT,
            data=payload,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "User-Agent": USER_AGENT,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            if exc.code in (429, 502, 503, 504) and attempt < max_attempts - 1:
                time.sleep(min(2.0 * (attempt + 1), 10.0))
                continue
            raise RuntimeError(f"GraphQL HTTP {exc.code}: {detail}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            if attempt < max_attempts - 1:
                time.sleep(min(2.0 * (attempt + 1), 10.0))
                continue
            raise RuntimeError(f"GraphQL network error: {exc}") from exc

    if body.get("errors"):
        raise RuntimeError(f"GraphQL errors: {body['errors']}")
    return body["data"]


def fetch_lists_and_memberships(token: str) -> tuple[dict[str, dict], dict[str, list[str]]]:
    """Fetch all viewer UserLists and paginate each list's items concurrently."""
    lists_query = """
    query {
      viewer {
        lists(first: 50) {
          nodes {
            id
            name
            slug
            description
            items { totalCount }
          }
        }
      }
    }
    """
    items_query = """
    query($listId: ID!, $cursor: String) {
      node(id: $listId) {
        ... on UserList {
          items(first: 100, after: $cursor) {
            pageInfo { hasNextPage endCursor }
            nodes { ... on Repository { id nameWithOwner } }
          }
        }
      }
    }
    """
    data = graphql(token, lists_query)
    lists_by_slug: dict[str, dict] = {}
    repo_list_ids: dict[str, list[str]] = defaultdict(list)

    for lst in data["viewer"]["lists"]["nodes"]:
        if not lst:
            continue
        slug = lst["slug"]
        total_count = int(lst["items"]["totalCount"])
        lists_by_slug[slug] = {
            "id": lst["id"],
            "name": lst["name"],
            "slug": slug,
            "description": lst.get("description") or "",
            "totalCount": total_count,
        }

    def _fetch_list_items(list_id: str) -> tuple[str, list[str]]:
        names: list[str] = []
        cursor: str | None = None
        while True:
            page = graphql(token, items_query, {"listId": list_id, "cursor": cursor})["node"]["items"]
            for repo in page["nodes"]:
                if repo and "nameWithOwner" in repo:
                    names.append(repo["nameWithOwner"])
            page_info = page["pageInfo"]
            if not page_info["hasNextPage"]:
                break
            cursor = page_info["endCursor"]
        return list_id, names

    non_empty_ids = [lst["id"] for lst in lists_by_slug.values() if lst["totalCount"] > 0]
    if non_empty_ids:
        with ThreadPoolExecutor(max_workers=4) as pool:
            for list_id, names in pool.map(_fetch_list_items, non_empty_ids):
                for name in names:
                    repo_list_ids[name].append(list_id)

    return lists_by_slug, dict(repo_list_ids)


def fetch_starred_repos(token: str) -> list[dict]:
    """Fetch all starred repositories for the authenticated viewer."""
    query = """
    query($cursor: String) {
      viewer {
        starredRepositories(first: 100, after: $cursor, orderBy: {field: STARRED_AT, direction: DESC}) {
          totalCount
          pageInfo { hasNextPage endCursor }
          edges {
            node {
              id
              nameWithOwner
              description
              primaryLanguage { name }
              repositoryTopics(first: 12) { nodes { topic { name } } }
            }
          }
        }
      }
    }
    """
    repos: list[dict] = []
    cursor: str | None = None
    while True:
        conn = graphql(token, query, {"cursor": cursor})["viewer"]["starredRepositories"]
        for edge in conn["edges"]:
            node = edge["node"]
            repos.append({
                "id": node["id"],
                "repo": node["nameWithOwner"],
                "lang": (node.get("primaryLanguage") or {}).get("name") or "",
                "topics": [t["topic"]["name"].lower() for t in node["repositoryTopics"]["nodes"]],
                "desc": (node.get("description") or "").replace("\n", " ").strip(),
            })
        if not conn["pageInfo"]["hasNextPage"]:
            break
        cursor = conn["pageInfo"]["endCursor"]
    return repos


def classify_repo(repo_info: dict) -> str:
    """Deterministically map a repository to one of the 16 Star List slugs."""
    repo = repo_info["repo"]
    if repo in OVERRIDES:
        return OVERRIDES[repo]

    repo_name = repo.split("/", 1)[1].lower() if "/" in repo else repo.lower()
    full_lower = repo.lower()
    topics_set = set(repo_info["topics"])
    blob = f"{repo_name} {' '.join(repo_info['topics'])} {repo_info['desc']}".lower()

    if any(k in blob for k in [
        "reverse-engineering", "reverse engineering", "decompiler", "decompile", "disassembler",
        "disassembly", "binary-analysis", "binary analysis", "hex-editor", "hex editor",
        "malware-analysis", "ghidra", "radare2", "rizin", "x64dbg", "apktool", "jadx",
        "imhex", "dnspy", "ilspy", "ida-pro", "frida", "raddebugger",
        "binary ninja", "binary-ninja", "binary_ninja",
        "hexdump", "binary formats", "binary-format", "cyberchef",
    ]):
        return "reverse-engineering-binary-analysis"

    if any(k in blob for k in [
        "pentest", "penetration", "osint", "darkweb", "red-team", "red team", "bug-bounty", "bugbounty",
        "bug hunting", "bughunter", "jailbreak", "vulnerability", "nuclei", "wazuh", "gitleaks",
        "mitmproxy", "port scanner", "rustscan", "rubber ducky", "badusb", "hacking", "ai-cybersecurity",
        "skillspector", "codex-security", "security-audit", "threat modeling", "blue defense", "adversarial-ai",
        "curl-impersonate",
    ]):
        return "cybersecurity-osint-red-team"

    if any(k in blob for k in [
        "whisper", "tts", "speech-to-text", "text-to-speech", "speech-recognition", "dubbing",
        "voice ai", "vibevoice", "voiceover", "voice-cloning", "sound effects", "sound-design",
        "comfyui", "stable-diffusion", "photogimp", "photo editor", "photocraft", "vectorcraft",
        "designcraft", "soundcraft", "artcraft", "gallery-dl", "youtube-to-markdown", "pipecat",
        "background-removal", "super-resolution", "image-restoration", "rembg", "web-audio",
        "music generation", "live2d", "vtuber",
    ]) and not any(k in blob for k in [
        "remotion", "manim", "hyperframes", "motion-graphics", "motion-design",
        "motion graphics", "motion design", "blender", "godot",
    ]):
        return "creative-multimodal-ai"

    if any(k in blob for k in [
        "video", "short-drama", "film", "ffmpeg", "subtitle", "motion-design", "motion-graphics",
        "motion design", "motion graphics", "remotion", "manim", "hyperframes", "lottie", "gsap", "explainer",
        "veo", "seedance", "sora", "opentoonz", "lightcraft", "filmcraft", "effectcraft",
        "blender", "godot", "3d-engine", "3d-modeling", "pixel-art", "vfx", "compositing",
        "game-engine", "game-development",
    ]):
        return "motion-graphics-video-3d"

    if any(k in blob for k in [
        "trading", "trader", "stock-market", "stocks", "ihsg", "fintech", "crypto", "defi",
        "bitcoin", "quant", "quantitative", "backtesting", "hedge-fund", "hedgefund", "hedge fund",
        "tradingview", "financial-markets", "market-data", "market data", "stock-data",
        "financial-data", "yahoo-finance", "robo-advisor", "fingpt",
    ]) or re.search(r"\bidx\b", blob):
        return "quant-trading-markets-web3"

    if any(k in blob for k in [
        "billing", "invoice", "accounting", "odoo", "job-search", "job application", "career",
        "paid-media", "meta-ads", "facebook-ads", "google-ads", "claude-ads", "marketing-skills",
        "claude-seo",
    ]) or re.search(r"\bcrm\b", blob):
        return "business-fintech-career"

    if re.search(r"\bawesome[- ]", blob) or any(k in blob for k in ["cheat-sheet", "roadmap", "free-programming-books", "a curated list of"]):
        if "agentic-awesome-skills" not in full_lower:
            return "awesome-lists-resources"

    if any(k in blob for k in [
        "macos", "android", "scrcpy", "redroid", "termux", "launcher", "homebrew", "virtualization",
        "titanium-browser", "tinycast", "codenotch", "mobile-mcp", "opendroid", "hermes-mobile", "ares (",
        "mobile-agent", "android_world",
    ]) or re.search(r"\bios\b", blob):
        return "os-utilities-macos-mobile"

    if any(k in blob for k in [
        "docker", "kubernetes", "self-hosted", "homelab", "cloudflare-workers", "cloudflare-pages",
        "cloudflare_temp_email", "edgetunnel", "vless", "trojan", "uptime", "status-page", "beszel",
        "dokploy", "mail-server", "postal", "listmonk", "archivebox", "archivy", "searxng", "startpage",
        "gethomepage", "kong", "leapp", "dagu", "codespaces-hermes-server",
    ]) and not any(k in blob for k in [
        "hermes-agent", "open-webui", "langfuse", "supermemory", "classifier-dev", "amrouter",
        "vertex2openai", "chatgpt-telegram-workers",
    ]):
        return "devops-cloud-self-hosted"

    if any(k in blob for k in [
        "scraper", "scraping", "crawlee", "scrapy", "autoscraper", "mediacrawler", "rsshub",
        "social media scheduler", "social-media-automation", "postiz", "autosocial", "maitian",
        "reverse-engineer-marketing", "auto-gmail", "changedetection", "unlisted youtube",
        "invisible playwright", "skyvern", "stagehand", "chatgpt-telegram-workers", "antigravity-cli-telegram",
    ]):
        return "automation-bots-growth"

    if any(k in blob for k in [
        "llama.cpp", "llamacpp", "mlx", "openvino", "gpt4all", "localai", "textgen", "open-webui",
        "exo-explore", "lightrag", "pageindex", "qanything", "vector-search",
        "typed-decision", "typed decision", "decision-model", "decision model", "system-one", "system one",
        "system 1", "llm gateway", "ai gateway", "new-api", "amrouter", "clawrouter", "vertex2openai", "muse2api",
        "gpt4free", "python-genai", "js-genai", "gemini-api", "chat-demo", "mem0", "supermemory", "headroom",
        "docling", "llm_wiki", "libretranslate", "langfuse", "classifier-dev", "opencodex", "n9router",
    ]) or "janhq/jan" in full_lower or re.search(r"\b(?:rag|jev|rig)\b", blob):
        return "llms-local-inference-rag"

    if any(k in blob for k in [
        "pandas", "statistics", "mathematical", "machine-learning", "data-science",
        "reinforcement-learning", "reinforcement learning", "deep-reinforcement-learning",
        "graph-theory", "graph-algorithms", "complex-networks",
    ]):
        return "data-science-ml-foundations"

    if any(k in blob for k in [
        "threejs", "three.js", "react-three", "design-system", "astryx", "magicui", "fumadocs",
        "headless-cms", "directus", "payload", "saas-boilerplate", "open-saas", "react-email",
        "onlook", "dyad", "m3e-canvas", "anime", "scroll-craft", "copilotkit", "generative-ui",
        "react-bits", "component-library", "components-react", "css-animations",
    ]) or "motiondivision/motion" in full_lower:
        return "modern-web-dev-ui-design"

    if any(k in full_lower for k in ["zed-industries/zed", "coder/coder", "larksuite/cli"]) or any(k in blob for k in [
        "tgrep", "dbx", "jsoncrack", "gitdiagram", "openreplay", "better-auth", "trailbase", "nango",
    ]):
        return "devtools-cli-terminal"

    if (
        any(k in repo_name for k in ["mcp", "skill", "skills", "prompt", "prompts", "cursorrules", "impeccable", "humanizer", "unslop", "hallmark"])
        or (
            bool(topics_set & {
                "mcp", "mcp-server", "mcp-servers", "model-context-protocol", "modelcontextprotocol",
                "agent-skills", "claude-skills", "claude-skill", "claude-code-skills",
                "claude-code-plugin", "codex-skills", "system-prompts",
            })
            and not any(k in repo_name for k in [
                "cli", "opencode", "hermes", "antigravity", "claude-code", "gemini-cli",
                "swarm", "harness", "goose", "openclaw", "paperclip", "ruflo", "squad", "agent",
            ])
        )
        or (
            bool(re.search(r"\b(?:mcp server|mcp servers|claude skill|claude code skill|agent skill|agent skills|skill pack|leaked system prompts)\b", blob))
            and not any(k in repo_name for k in ["cli", "opencode", "hermes", "antigravity", "harness"])
        )
    ):
        return "mcp-servers-agent-skills"

    if any(k in blob for k in [
        "agent", "claude", "codex", "antigravity", "mcp", "opencode", "hermes", "skill", "aichat",
        "forgecode", "cline", "aider", "autogpt", "langchain", "letta", "khoj", "botmux",
        "windmill", "treg", "craft-anything", "cua",
        "coding assistant", "coding-assistants", "spec-driven-development",
    ]):
        return "ai-agents-coding-assistants"

    lang = repo_info["lang"]
    if lang == "Jupyter Notebook":
        return "data-science-ml-foundations"
    if lang in ("TypeScript", "JavaScript", "CSS", "HTML", "Svelte", "Vue"):
        return "modern-web-dev-ui-design"
    if lang in ("Swift", "Kotlin", "Dart"):
        return "os-utilities-macos-mobile"
    if lang in ("Go", "Shell", "Dockerfile"):
        return "devops-cloud-self-hosted"
    return "devtools-cli-terminal"


def apply_list_assignments(
    token: str,
    assignments: list[tuple[dict, str, list[str]]],
    lists_by_slug: dict[str, dict],
) -> int:
    """Assign uncategorized repositories to their target Star Lists in GraphQL batches."""
    applied = 0
    for start in range(0, len(assignments), BATCH_SIZE):
        batch = assignments[start : start + BATCH_SIZE]
        var_defs = []
        mutations = []
        variables: dict[str, object] = {}

        for idx, (repo_info, target_slug, existing_ids) in enumerate(batch):
            assert not existing_ids, f"Refusing to overwrite existing list memberships on {repo_info['repo']}"
            target_id = lists_by_slug[target_slug]["id"]
            new_list_ids = list(dict.fromkeys([*existing_ids, target_id]))
            var_name = f"input{idx}"
            var_defs.append(f"${var_name}: UpdateUserListsForItemInput!")
            mutations.append(
                f"m{idx}: updateUserListsForItem(input: ${var_name}) {{ item {{ ... on Repository {{ nameWithOwner }} }} }}"
            )
            variables[var_name] = {
                "itemId": repo_info["id"],
                "listIds": new_list_ids,
            }

        query = f"mutation({', '.join(var_defs)}) {{ {' '.join(mutations)} }}"
        graphql(token, query, variables)
        applied += len(batch)
        print(f"Applied batch {start // BATCH_SIZE + 1}: {applied}/{len(assignments)} repositories categorized.")
        if start + BATCH_SIZE < len(assignments):
            time.sleep(0.25)

    return applied


def update_list_descriptions(token: str, lists_by_slug: dict[str, dict]) -> int:
    """Update Star List descriptions via GraphQL updateUserList where changed."""
    updated = 0
    for slug, desired_desc in LIST_DESCRIPTIONS.items():
        if slug not in lists_by_slug:
            raise RuntimeError(f"Expected Star List slug missing on GitHub: {slug}")
        if len(desired_desc) > 160:
            raise RuntimeError(f"Description for {slug} exceeds 160 chars ({len(desired_desc)})")
        lst = lists_by_slug[slug]
        if lst["description"] == desired_desc:
            continue
        mutation = """
        mutation($input: UpdateUserListInput!) {
          updateUserList(input: $input) {
            list { slug description }
          }
        }
        """
        graphql(token, mutation, {"input": {"listId": lst["id"], "description": desired_desc}})
        updated += 1
        print(f"Updated description for {slug}")
        time.sleep(0.15)
    return updated


def main() -> int:
    parser = argparse.ArgumentParser(description="Categorize uncategorized GitHub starred repositories.")
    parser.add_argument("--dry-run", action="store_true", help="Preview categorization counts without mutating GitHub.")
    parser.add_argument("--apply", action="store_true", help="Assign uncategorized starred repositories into Star Lists.")
    parser.add_argument(
        "--update-descriptions",
        action="store_true",
        help="Update descriptions on the 16 Star Lists to clean English summaries.",
    )
    args = parser.parse_args()

    token = resolve_token()
    with ThreadPoolExecutor(max_workers=2) as pool:
        lists_future = pool.submit(fetch_lists_and_memberships, token)
        starred_future = pool.submit(fetch_starred_repos, token)
        lists_by_slug, repo_list_ids = lists_future.result()
        starred = starred_future.result()

    uncategorized = [r for r in starred if not repo_list_ids.get(r["repo"])]
    assignments: list[tuple[dict, str, list[str]]] = []
    additions_by_slug: dict[str, int] = defaultdict(int)

    for repo_info in uncategorized:
        target_slug = classify_repo(repo_info)
        if target_slug not in lists_by_slug:
            raise RuntimeError(f"Target Star List slug '{target_slug}' not found for {repo_info['repo']}")
        assignments.append((repo_info, target_slug, repo_list_ids.get(repo_info["repo"], [])))
        additions_by_slug[target_slug] += 1

    print(f"Total starred: {len(starred)} | Already categorized: {len(starred) - len(uncategorized)} | Uncategorized: {len(uncategorized)}")
    print("Per-list projection (existing + new = final):")
    for slug in sorted(lists_by_slug, key=lambda s: -(lists_by_slug[s]["totalCount"] + additions_by_slug[s])):
        existing = lists_by_slug[slug]["totalCount"]
        added = additions_by_slug[slug]
        print(f"  {slug:36s} {existing:3d} + {added:3d} = {existing + added:3d}")

    if not args.apply and not args.update_descriptions:
        print("Dry-run complete (no mutations performed).")
        return 0

    if args.apply and assignments:
        apply_list_assignments(token, assignments, lists_by_slug)
    elif args.apply:
        print("No uncategorized repositories to assign.")

    if args.update_descriptions:
        desc_count = update_list_descriptions(token, lists_by_slug)
        print(f"List descriptions updated: {desc_count}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
