/// <reference types="vite/client" />
/// <reference types="node" />

import type mermaid from 'mermaid'
import type { DefineComponent } from 'vue'

declare global {
  interface Window {
    mermaid: typeof mermaid
  }
}

declare module '*.vue' {
  const component: DefineComponent<Record<string, unknown>, Record<string, unknown>, any>
  export default component
}
