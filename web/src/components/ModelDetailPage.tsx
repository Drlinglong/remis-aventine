import { ArrowDownToLine, ArrowLeft, ArrowUpRight } from 'lucide-react';
import { executionSettings, reasoningLabel } from '../data/executionSettings';
import { modelDetailHref } from '../data/modelDetailUrl';
import { pageHref } from '../data/navigation';
import { observedThroughput } from '../data/v03VisualMetrics';
import { zhEnBaseName } from '../data/zhEnProfileName';
import { NOVEMBER_REPORT, NOVEMBER_SCORE_VERSION, OPENAI_COST_METHOD, zhEnSource } from '../data/zhEnSource';
import { useI18n } from '../i18n/I18nProvider';
import type { ZhEnDirectionResult, ZhEnPreviewArtifact, ZhEnPreviewProfile } from '../types/zhEnPreview';
import { VendorLogo } from './VendorLogo';
import './evidence.css';

const base = import.meta.env.BASE_URL;
const docs = 'https://github.com/Drlinglong/remis-aventine/blob/main/docs';

function DirectionEvidence({ title, result }: { title: string; result: ZhEnDirectionResult }) {
  const { t, locale } = useI18n();
  const zh = locale === 'zh-CN';
  const number = new Intl.NumberFormat(locale);
  const percent = new Intl.NumberFormat(locale, { style: 'percent', maximumFractionDigits: 1 });
  return (
    <section className="evidence-direction">
      <div className="evidence-direction-head">
        <h3>{title}</h3>
        <p className="evidence-direction-total">
          <strong>{result.score.toFixed(2)}</strong> <span>/ 100</span>
        </p>
      </div>
      <dl className="evidence-direction-list">
        {(['soft', 'hard'] as const).map((kind) => {
          const measure = result[kind];
          return (
            <div key={kind}>
              <dt>{t(kind === 'soft' ? 'manifest.soft' : 'manifest.hard')}</dt>
              <dd className="evidence-direction-score">{measure.score.toFixed(2)}%</dd>
              <dd className="evidence-track" aria-hidden="true">
                <span className={'evidence-fill evidence-fill-' + kind} style={{ inlineSize: measure.score + '%' }} />
              </dd>
              <dd className="evidence-direction-coverage">
                <span>{number.format(measure.resolved)} / {number.format(measure.total)} {zh ? '已决' : 'resolved'} ({percent.format(measure.coverage)})</span>
                <span>{number.format(measure.points)} {kind === 'soft' ? (zh ? '偏好分' : 'preference points') : (zh ? '项通过' : 'passed')}</span>
              </dd>
            </div>
          );
        })}
      </dl>
    </section>
  );
}

function RoundNotes({ artifact, profile }: { artifact: ZhEnPreviewArtifact; profile: ZhEnPreviewProfile }) {
  const { locale } = useI18n();
  const zh = locale === 'zh-CN';
  if (artifact.score_version === NOVEMBER_SCORE_VERSION && executionSettings(profile)?.provider === 'openai') {
    return (
      <aside className="evidence-note">
        <h3>{zh ? '11 月固定锚点评测' : 'November fixed-anchor round'}</h3>
        <p>{zh
          ? '通过 OpenAI Responses API 直连运行。生成费用依据请求的 token 用量和 Standard 费率估算，裁判费用在本轮报告中单列。'
          : 'Generation ran through the OpenAI Responses API. Estimated generation cost uses request token usage at Standard rates. Judging fees are listed separately in the round report.'}</p>
        <div className="evidence-inline-links">
          <a href={NOVEMBER_REPORT}>{zh ? '本轮结果与裁判路线' : 'Round results and judge routes'} <ArrowUpRight size={14} aria-hidden="true" /></a>
          <a href={OPENAI_COST_METHOD}>{zh ? '生成费用估算方法' : 'Generation cost method'} <ArrowUpRight size={14} aria-hidden="true" /></a>
        </div>
      </aside>
    );
  }
  if (artifact.score_version === 'v0.3-zh-en-anchors-20261009-v1') {
    const anthropic = profile.model_id.startsWith('anthropic/');
    return (
      <aside className="evidence-note">
        <h3>{zh ? '10 月裁判与路由' : 'October judges and routes'}</h3>
        <p>{anthropic
          ? (zh ? 'GPT-6 Luna（high）和 DeepSeek V4.1 Flash（high）主审。缺票或分歧时，由 Gemini 3.8 Flash（medium）补裁。' : 'GPT-6 Luna (high) and DeepSeek V4.1 Flash (high) serve as primary judges. Gemini 3.8 Flash (medium) handles missing or disputed votes.')
          : (zh ? 'DeepSeek V4.1 Flash（high）和 Gemini 3.8 Flash（medium）主审。Luna 因同家族回避，MiMo 的路由均未通过速度预检。' : 'DeepSeek V4.1 Flash (high) and Gemini 3.8 Flash (medium) serve as judges. Luna recuses by family, and all tested MiMo routes fell short of preflight requirements.')}</p>
        <p>{zh
          ? '≥30 输出 token/s 是路由的预检门槛。通过预检后固定端点，关闭供应商自动回退。DeepInfra 实测约 29.4 token/s 后被隔离，未发送的调用转往 Fireworks，已完成的票保留。'
          : 'Route preflight required ≥30 output tokens/s. Qualified routes were pinned with provider fallback disabled. After a live response at about 29.4 tokens/s, DeepInfra was quarantined. Unsent work moved to Fireworks and completed votes were retained.'}</p>
        {anthropic && <p>{zh
          ? '切换时有 3 次补裁的结果及费用未确认，这些请求未重新发出。已记录裁判费用为下界。'
          : 'Three fallback calls at the transition have unconfirmed outcomes and fees. The calls were left unrepeated, and the recorded judging cost is a lower bound.'}</p>}
        <div className="evidence-inline-links">
          <a href={base + 'data/v03-judge-routes-20261009.json'}>{zh ? '路由记录' : 'Route record'} <ArrowUpRight size={14} aria-hidden="true" /></a>
          <a href={docs + '/zh-en-fixed-anchor-panel-20261009.md'}>{zh ? '本轮报告' : 'Round report'} <ArrowUpRight size={14} aria-hidden="true" /></a>
        </div>
      </aside>
    );
  }
  if (artifact.score_version === 'v0.3-zh-en-anchors-local-20261001-v1') {
    return (
      <aside className="evidence-note">
        <h3>{zh ? '本地评测配方' : 'Local evaluation recipe'}</h3>
        <p>{profile.model_id.startsWith('bilibili/')
          ? (zh ? 'LM Studio · RTX 5090 · Q8_0 · temperature 0 · 推理关闭。' : 'LM Studio · RTX 5090 · Q8_0 · temperature 0 · thinking off.')
          : (zh ? 'LM Studio · RTX 5090 · Q4_K_S · temperature 0.3 · 推理开启。' : 'LM Studio · RTX 5090 · Q4_K_S · temperature 0.3 · thinking on.')}</p>
        <p>{zh
          ? '分数对应本次量化与推理配方。硬件与电费未计量，因此从成本排名中排除。'
          : 'Scores describe this quantization and decoding recipe. Hardware and electricity costs are unmeasured, so this recipe is excluded from cost ranking.'}</p>
        <a href={docs + '/local-model-evaluation-2026-10-01.md'}>{zh ? '本轮配方与运行记录' : 'Local recipes and execution notes'} <ArrowUpRight size={14} aria-hidden="true" /></a>
      </aside>
    );
  }
  return null;
}

export function ModelDetailPage({
  artifact,
  profile,
  onBack,
  versions = [],
}: {
  artifact: ZhEnPreviewArtifact;
  profile: ZhEnPreviewProfile;
  onBack: () => void;
  versions?: ZhEnPreviewArtifact[];
}) {
  const { t, locale } = useI18n();
  const zh = locale === 'zh-CN';
  const number = new Intl.NumberFormat(locale);
  const usd = new Intl.NumberFormat(locale, { style: 'currency', currency: 'USD', currencyDisplay: 'code', minimumFractionDigits: 4 });
  const { filename, date } = zhEnSource(artifact);
  const name = zhEnBaseName(profile);
  const settings = executionSettings(profile);
  const { telemetry } = profile;
  const verified = telemetry.verified_cost;
  const cap = telemetry.generation_cost_upper_bound_usd;
  const costLabel = cap !== undefined ? t('table.costUpperBound') : telemetry.cost_source ? t('manifest.estimatedCost') : (zh ? '生成费用' : 'Generation cost');
  const cost = cap !== undefined ? '≤ ' + usd.format(cap) : telemetry.cost_usd === null ? t('common.notMeasured') : usd.format(telemetry.cost_usd);
  const zhEn = profile.directions['zh-CN->en'];
  const enZh = profile.directions['en->zh-CN'];
  const absent = zh ? '未记录' : 'Unrecorded';

  return (
    <article className="evidence-page evidence-model">
      <button type="button" className="evidence-back" onClick={onBack}>
        <ArrowLeft size={16} aria-hidden="true" /> {zh ? '返回榜单' : 'Back to leaderboard'}
      </button>
      <header className="evidence-page-intro evidence-model-intro">
        <div className="evidence-model-heading">
          <VendorLogo signals={[profile.model_family, profile.model_id]} size={44} fallback={name} />
          <div>
            <p className="evidence-kicker">{t('manifest.eyebrow')}</p>
            <h1>{name}</h1>
            <p className="evidence-model-identity">
              <code>{profile.model_id}</code>
              <span className="evidence-labeled-setting">{reasoningLabel(profile, zh)}</span>
            </p>
          </div>
        </div>
        <dl className="evidence-main-score">
          <div>
            <dt>{zh ? '中英综合分' : 'Bilingual score'}</dt>
            <dd><strong>{profile.zh_en_score.toFixed(2)}</strong> <span>/ 100</span></dd>
          </div>
          <div><dt>{t('manifest.soft')}</dt><dd>{((zhEn.soft.score + enZh.soft.score) / 2).toFixed(2)}%</dd></div>
          <div><dt>{t('manifest.hard')}</dt><dd>{((zhEn.hard.score + enZh.hard.score) / 2).toFixed(2)}%</dd></div>
        </dl>
      </header>

      <div className="evidence-version">
        <time dateTime={date}>{date}</time>
        <code>{artifact.score_version}</code>
      </div>
      {versions.length > 1 && <nav className="evidence-nav evidence-versions" aria-label={zh ? '该配方的成绩版本' : 'Score versions for this recipe'}>
        {versions.map((version) => (
          <a key={version.score_version} href={modelDetailHref(profile.model_id, locale, undefined, undefined, version.score_version)}
            aria-current={version.score_version === artifact.score_version ? 'page' : undefined}>
            {version.anchor_panel ? (zh ? '锚点复核' : 'Anchor recheck') : (zh ? '原始成绩' : 'Original score')}
          </a>
        ))}
      </nav>}

      <section className="evidence-section">
        <div className="evidence-section-head">
          <h2>{zh ? '分方向成绩' : 'Scores by direction'}</h2>
          <p>{zh
            ? '每方向计入 60% 软偏好和 40% 硬可靠性。覆盖率为已裁决数除以总数。'
            : 'Each direction weights soft preference at 60% and hard reliability at 40%. Coverage is the share of cases resolved.'}</p>
        </div>
        <div className="evidence-direction-grid">
          <DirectionEvidence title={zh ? '简体中文 → 英语' : 'Simplified Chinese → English'} result={zhEn} />
          <DirectionEvidence title={zh ? '英语 → 简体中文' : 'English → Simplified Chinese'} result={enZh} />
        </div>
        <p className="evidence-note">
          {zh ? '公开结果提供聚合分数与已裁决样本数，置信区间未发布。' : 'The release provides aggregate scores and resolved sample counts. Confidence intervals are unpublished.'}
          {' '}<a href={pageHref('methodology', locale)}>{zh ? '计分方法与适用范围' : 'Scoring and limitations'} <ArrowUpRight size={14} aria-hidden="true" /></a>
        </p>
      </section>

      <section className="evidence-section">
        <div className="evidence-section-head">
          <h2>{zh ? '生成费用与运行数据' : 'Generation cost & runtime'}</h2>
        </div>
        <dl className="evidence-runtime">
          <div>
            <dt>{costLabel}</dt><dd>{cost}</dd>
            <dd className="evidence-cost-note">{telemetry.cost_rank_eligible
              ? (telemetry.cost_source ? t('table.estimated') : verified ? t('table.providerVerified') : (zh ? '已观测' : 'Observed'))
              : t('table.notRankable')}</dd>
          </div>
          <div><dt>{t('manifest.elapsed')}</dt><dd>{t('common.minutes', { value: (telemetry.elapsed_seconds / 60).toFixed(1) })}</dd></div>
          <div><dt>{t('manifest.tokens')}</dt><dd>{number.format(telemetry.total_tokens)}</dd></div>
          <div><dt>{t('manifest.throughput')}</dt><dd>{observedThroughput(profile).toFixed(1)} tok/s</dd></div>
        </dl>
        {verified && <p className="evidence-note">
          {t('manifest.verifiedCopy', { amount: verified.amount.toFixed(2), rate: verified.cny_per_usd, date: verified.converted_on })}
        </p>}
        <RoundNotes artifact={artifact} profile={profile} />
      </section>

      <section className="evidence-section">
        <div className="evidence-section-head">
          <h2>{zh ? '执行配置与公开证据' : 'Execution settings & evidence'}</h2>
          <p>{zh
            ? '“默认配置”表示请求省略了显式推理参数，实际使用的供应商默认强度未记录。'
            : '“Default” means the request omitted explicit reasoning controls. The provider’s effective default effort is unrecorded.'}</p>
        </div>
        <dl className="evidence-runtime evidence-config">
          <div><dt>{zh ? '推理设置（请求值）' : 'Reasoning setting (requested)'}</dt><dd>{reasoningLabel(profile, zh)}</dd></div>
          <div><dt>{zh ? '请求输出 token 上限' : 'Requested output token limit'}</dt><dd>{settings ? number.format(settings.max_output_tokens) : absent}</dd></div>
          <div><dt>{zh ? '供应商记录' : 'Recorded provider'}</dt><dd>{settings?.provider ?? absent}</dd></div>
        </dl>
        {settings?.generation && <aside className="evidence-note">
          <h3>{zh ? '批量输出可靠性' : 'Batch output reliability'}</h3>
          <p>{zh
            ? '本次运行有 ' + settings.generation.calls + ' 次调用，覆盖 ' + settings.generation.entries + ' 条译文。原始格式通过 ' + settings.generation.raw_contract_pass + ' / ' + settings.generation.calls + '，经解析与规范化后通过 ' + settings.generation.final_contract_pass + ' / ' + settings.generation.calls + '，空响应 ' + settings.generation.empty_responses + '。'
            : settings.generation.calls + ' calls covered ' + settings.generation.entries + ' translation entries. Raw format passed in ' + settings.generation.raw_contract_pass + ' of ' + settings.generation.calls + ' calls. After parsing and normalization, ' + settings.generation.final_contract_pass + ' of ' + settings.generation.calls + ' passed. There were ' + settings.generation.empty_responses + ' empty responses.'}</p>
        </aside>}
        <dl className="evidence-provenance">
          <div><dt>{zh ? '结果来源提交' : 'Result source commit'}</dt><dd><code>{artifact.source_commit}</code></dd></div>
          <div><dt>{t('manifest.identity')}</dt><dd><code>{profile.execution_identity_sha256}</code></dd></div>
          <div><dt>{t('manifest.protocol')}</dt><dd><code>{artifact.protocol}</code></dd></div>
          {artifact.anchor_panel && <div><dt>{zh ? '裁判版本' : 'Judge revision'}</dt><dd><code>{artifact.anchor_panel.judge_revision}</code></dd></div>}
          {artifact.anchor_panel && <div><dt>{zh ? '锚点清单哈希' : 'Anchor manifest hash'}</dt><dd><code>{artifact.anchor_panel.manifest_sha256}</code></dd></div>}
        </dl>
        <p className="evidence-disclosure">{zh
          ? '密封试题、提示词和候选译文保存在私有语料库。'
          : 'The sealed exam, prompts, and candidate translations are kept in the private corpus.'}</p>
        <div className="evidence-inline-links">
          <a href={base + 'data/' + filename} download={filename}>{zh ? '该批次结果 JSON' : 'Release result JSON'} <ArrowDownToLine size={15} aria-hidden="true" /></a>
          <a href={base + 'data/v03-execution-settings.json'}>{zh ? '运行参数记录' : 'Execution settings'} <ArrowUpRight size={15} aria-hidden="true" /></a>
        </div>
      </section>
    </article>
  );
}
