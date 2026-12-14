import type { ZhEnPreviewProfile } from '../types/zhEnPreview';
import { reasoningLabel } from './executionSettings';

const DISPLAY_NAMES: Record<string, string> = {
  'anthropic/claude-haiku-5.5': 'Claude Haiku 5.5',
  'openai/gpt-6.1-terra': 'GPT-6.1 Terra',
  'openai/gpt-6.2-sol': 'GPT-6.2 Sol',
  'openai/gpt-6.2-astra': 'GPT-6.2 Astra',
  'openai/gpt-6.1-sol': 'GPT-6.1 Sol',
  'bilibili/index-translate-9b-q8_0': 'Index-Translate 9B · Q8_0',
  'xiaomi/mimo-v2.6-distill-qwen-9b-q4_k_s': 'MiMo V2.6 Distill Qwen 9B · Q4_K_S',
  'openai/gpt-6-luna': 'GPT-6 Luna',
  'openai/gpt-6-sol': 'GPT-6 Sol',
  'xiaomi/mimo-v2.6-pro': 'MiMo-V2.6-Pro',
  'deepseek/deepseek-v4.1-flash': 'DeepSeek V4.1 Flash',
  'stepfun/step-5-preview': 'Step 5 Preview',
  'openai/gpt-5.6-sol-pro': 'GPT-5.6 Sol Pro',
  'qwen/qwen3.8-max': 'Qwen 3.8 Max',
  'meituan/longcat-2.0': 'LongCat 2.0',
  'google/gemini-3.7-flash': 'Gemini 3.7 Flash',
  'deepseek/deepseek-v4-pro-0813': 'DeepSeek V4 Pro',
  'moonshotai/kimi-k3': 'Kimi K3',
  'openai/gpt-5.6-terra': 'GPT-5.6 Terra',
  'x-ai/grok-4.6': 'Grok 4.6',
  'tencent/hy3': 'HY3',
  'meta/muse-spark-1.2': 'Muse Spark 1.2',
  'minimax/minimax-m3': 'MiniMax M3',
  'openai/gpt-5.6-luna': 'GPT-5.6 Luna',
  'qwen/qwen3.8-27b': 'Qwen 3.8 27B',
  'deepseek/deepseek-v4-flash-0731': 'DeepSeek V4 Flash',
  'xiaomi/mimo-v2.5': 'MiMo V2.5',
  'upstage/solar-pro4': 'Solar Pro 4',
  'nvidia/nemotron-3.5-lightning': 'Nemotron 3.5 Lightning',
};

export function zhEnBaseName(profile: ZhEnPreviewProfile): string {
  return DISPLAY_NAMES[profile.model_id] ?? profile.model_id.split('/').pop() ?? profile.model_id;
}

export function zhEnProfileName(profile: ZhEnPreviewProfile, zh = false): string {
  return `${zhEnBaseName(profile)} (${reasoningLabel(profile, zh)})`;
}
