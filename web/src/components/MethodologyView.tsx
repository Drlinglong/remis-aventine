import { useI18n } from '../i18n/I18nProvider';
import { NOVEMBER_REPORT, OPENAI_COST_METHOD } from '../data/zhEnSource';

const docs = 'https://github.com/Drlinglong/remis-aventine/blob/main/docs';

export function MethodologyView() {
  const { locale } = useI18n();
  const zh = locale === 'zh-CN';

  return (
    <article className="methodology-page">
      <header>
        <h1 className="display-serif">{zh ? '评测方法' : 'Evaluation methodology'}</h1>
        <p>{zh
          ? '公开榜单覆盖简体中文→英语与英语→简体中文。评测对象是完整翻译配方，包括模型、提示词、术语、解码和校验设置。'
          : 'The published leaderboard covers Simplified Chinese → English and English → Simplified Chinese. It measures complete recipes, including the model, prompts, glossary, decoding, and validation settings.'}</p>
      </header>

      <section className="av-card">
        <h2>{zh ? '中英得分怎么算' : 'How bilingual scores work'}</h2>
        <p>{zh
          ? '每个方向按 60% 软偏好与 40% 硬可靠性计分。中英综合分取两个方向的等权平均。'
          : 'Each direction combines 60% soft preference and 40% hard reliability. The bilingual score averages the two directions equally.'}</p>
        <p>{zh
          ? '软偏好通过匿名配对裁决比较译文质量。硬可靠性检查执行、格式、结构与占位符。未决案例降低覆盖率，软偏好按已裁决案例计分。'
          : 'Blind pairwise judgments assess translation quality. Hard reliability checks execution, format, structure, and placeholders. Unresolved cases lower coverage, and soft preference is scored on resolved cases.'}</p>
        <p>{zh
          ? '增量评测复用冻结对手。原始循环赛和增量成绩各有评分版本，跨版本排序仅供参考。'
          : 'Incremental rounds reuse frozen opponents as anchors. The original tournament and incremental rounds each have scoring versions. Use cross-version rankings as a rough comparison.'}</p>
        <a href={`${docs}/zh-en-fixed-anchor-panel-20260925.md`}>{zh ? '固定锚点协议与覆盖率' : 'Fixed-anchor protocol and coverage'}</a>
      </section>

      <section className="av-card">
        <h2>{zh ? '2026-11-25 · GPT 增量评测' : '25 Nov 2026 · GPT fixed-anchor round'}</h2>
        <p>{zh
          ? 'GPT-6.2 Sol、GPT-6.1 Terra 和 GPT-6.2 Astra 通过 OpenAI Responses API 以 medium 推理强度参加同一份冻结试卷，每款完成 44 次生成，覆盖 76 条译文。'
          : 'GPT-6.2 Sol, GPT-6.1 Terra, and GPT-6.2 Astra used the OpenAI Responses API at medium reasoning effort on the same frozen exam. Each completed 44 generation calls covering 76 translation entries.'}</p>
        <p>{zh
          ? 'DeepSeek V4.1 Flash 通过 Fireworks 参与双审。Gemini 3.8 Flash（Google AI Studio）低于速度门槛后，由 Gemini 4 Hydrogen（Vertex）接手剩余调用。跨模型的换序审计记为未决。'
          : 'DeepSeek V4.1 Flash via Fireworks served as one judge. Gemini 4 Hydrogen via Vertex took over the remaining calls after Gemini 3.8 Flash via Google AI Studio fell below the speed threshold. Swap audits that crossed judge models were marked unresolved.'}</p>
        <p>{zh
          ? '榜单和成本图纳入按 token 用量与缓存费率核算的生成费用估算。裁判费用单独报告。'
          : 'The leaderboard and cost charts include generation estimates based on token usage and cache pricing. Judging fees are reported separately.'}</p>
        <ul>
          <li><a href={NOVEMBER_REPORT}>{zh ? '本轮报告、覆盖率与裁判路线' : 'Round report, coverage, and judge routes'}</a></li>
          <li><a href={OPENAI_COST_METHOD}>{zh ? 'OpenAI 生成费用估算方法' : 'OpenAI generation cost method'}</a></li>
        </ul>
      </section>

      <section className="av-card">
        <h2>{zh ? '其他公开评测与协议' : 'Other published rounds and protocols'}</h2>
        <ul>
          <li><a href={`${docs}/zh-en-fixed-anchor-panel-20261009.md`}>{zh ? '10 月增量评测与裁判路线' : 'October fixed-anchor results and judge routes'}</a></li>
          <li><a href={`${docs}/local-model-evaluation-2026-10-01.md`}>{zh ? '本地模型配方与结果' : 'Local model recipes and results'}</a></li>
          <li><a href={`${docs}/zh/developer/benchmark_scoring_quick_reference.md`}>{zh ? '评分与校准速查' : 'Scoring and calibration guide (Chinese)'}</a></li>
          <li><a href={`${docs}/zh/developer/evaluation_protocol_v0_3.md`}>{zh ? 'v0.3 多语言执行与裁判协议' : 'v0.3 multilingual execution and judging protocol (Chinese)'}</a></li>
          <li><a href="https://github.com/Drlinglong/remis-aventine/issues/6">{zh ? 'Issue #6 · 多语言基准的能力权重与阶段规则' : 'Issue #6 · Multilingual benchmark capability weights and stage rules'}</a></li>
        </ul>
      </section>
    </article>
  );
}
