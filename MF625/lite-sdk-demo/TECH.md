# Technical Manual — SDK Capability Showcase

## Features & Implementation

| Feature | Technology | Description |
|---------|-----------|-------------|
| Character Switching | XmovAvatar SDK | Switch between multiple digital human characters |
| Voice Options | XmovAvatar TTS | Multiple voice presets per character |
| Background Theme | CSS + SDK Layout | Transparent, tech, dark, warm themes |
| Motion | SDK walk_config | Idle animations and path-based walking |
| SSML Editor | CodeMirror + SDK | Live SSML editing with executeSsml() |
| Custom Widgets | SDK uievent + proxyWidget | show_image, show_video, show_text, show_model3d, bgm |
| AI Assistant | LLM + SDK | Natural language commands to configure the SDK |

## Architecture

```
┌──────────────────┐  ┌───────────────┐  ┌──────────────┐
│   Control Panel  │  │  SSML Editor  │  │ AI Assistant │
│  Character/Voice │  │ CodeMirror +  │  │  LLM → SDK   │
│  Background/Motion│ │   Execute     │  │  Commands    │
└────────┬─────────┘  └──────┬───────┘  └──────┬───────┘
         │                   │                  │
         └───────────────────┼──────────────────┘
                             │
                    SDK Container (#sdk-container)
                             │
              ┌──────────────┼──────────────┐
              │              │              │
        RenderCanvas  CustomWidget   PerformanceHUD
```

## SDK Key Composables

```ts
// useSDK — core SDK wrapper
const { initSDK, executeSsml, interrupt, setVolume,
        offline, destroy, currentSpeakState, currentWalkState,
        lastInitError, performanceStats } = useSDK('#sdk-container', logger)

// useCustomWidget — uievent proxyWidget handler
const { customWidgets, clearWidgets } = useCustomWidget()

// useYoulingApi — window.__youlingUi API surface
const uiApi = useYoulingApi({ showConfigDrawer, sdkWidgets, ... })
```

## Environment Variables

```env
VITE_APP_ID=           # SDK App ID
VITE_APP_SECRET=       # SDK App Secret
VITE_LLM_API_KEY=      # LLM API Key (for AI Assistant)
VITE_ASR_APP_ID=       # Tencent Cloud APPID
VITE_ASR_SECRET_ID=    # Tencent Cloud SecretId
VITE_ASR_SECRET_KEY=   # Tencent Cloud SecretKey
```
