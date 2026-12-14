import { useState } from 'react';
import { SlidersHorizontal } from 'lucide-react';
import { useI18n } from '../i18n/I18nProvider';
import { defaultModelIds } from '../data/modelSelection';
import { zhEnProfileName } from '../data/zhEnProfileName';
import { publishedVersions, zhEnSource } from '../data/zhEnSource';
import type { ZhEnPreviewProfile } from '../types/zhEnPreview';
import { VendorLogo } from './VendorLogo';
import { Modal } from './Modal';

export function ModelSelection({ profiles, selected, onChange }: {
  profiles: ZhEnPreviewProfile[]; selected: string[]; onChange: (ids: string[]) => void;
}) {
  const { locale } = useI18n();
  const zh = locale === 'zh-CN';
  const [draft, setDraft] = useState<string[] | null>(null);
  const [query, setQuery] = useState('');
  const defaults = defaultModelIds(profiles);
  const custom = selected.length !== defaults.length || !defaults.every((id) => selected.includes(id));
  const visible = profiles.filter((p) => (zhEnProfileName(p, zh) + ' ' + p.model_id).toLowerCase().includes(query.trim().toLowerCase()));
  const batches = publishedVersions.filter((version) => profiles.some((p) => p.score_version === version));
  function close() {
    setDraft(null);
    setQuery('');
  }
  return <>
    <button className={'control filter' + (custom ? ' applied' : '')} aria-haspopup="dialog"
      onClick={() => setDraft(selected)}><SlidersHorizontal size={16} />{zh ? '筛选' : 'Filters'}
      {custom && <b>{selected.length}</b>}
    </button>
    {draft && <Modal title={zh ? '筛选翻译配方' : 'Filter recipes'} onClose={close}>
      <p>{zh ? '默认显示每条产品线的最新版本。榜单和分析图表共用选择。'
        : 'By default each product line shows its latest release. Your selection also applies to analysis.'}</p>
      <input type="search" className="sheet-search" data-focus aria-label={zh ? '查找配方' : 'Find recipes'}
        placeholder={zh ? '输入模型名或厂商…' : 'Model or vendor…'} value={query}
        onChange={(e) => setQuery(e.target.value)} />
      <div className="select-actions">
        <button onClick={() => setDraft(profiles.map((p) => p.model_id))}>{zh ? '全选' : 'Select all'}</button>
        <button onClick={() => setDraft([])}>{zh ? '清空' : 'Clear'}</button>
        <button onClick={() => setDraft(defaults)}>{zh ? '恢复默认' : 'Reset to default'}</button>
        {batches.length > 1 && <select aria-label={zh ? '仅选择某一批次' : 'Select one release'} value=""
          onChange={(e) => { setDraft(profiles.filter((p) => p.score_version === e.target.value).map((p) => p.model_id)); setQuery(''); }}>
          <option disabled value="">{zh ? '按批次选择' : 'By release'}</option>
          {batches.map((score_version) => score_version && <option key={score_version} value={score_version}>
            {zhEnSource({ score_version }).date}
          </option>)}
        </select>}
      </div>
      <div className="recipe-list">
        {visible.map((p) => <label key={p.model_id}>
          <input type="checkbox" checked={draft.includes(p.model_id)}
            onChange={(e) => setDraft(e.target.checked ? [...draft, p.model_id] : draft.filter((id) => id !== p.model_id))} />
          <VendorLogo signals={[p.model_family, p.model_id]} size={19} fallback={zhEnProfileName(p)} />
          <span>{zhEnProfileName(p, zh)}
            {!defaults.includes(p.model_id) && <small>{zh ? '早期版本' : 'Earlier release'}</small>}
          </span>
        </label>)}
        {visible.length === 0 && <p>{zh ? '没有匹配的配方。' : 'No matching recipes.'}</p>}
      </div>
      <button type="button" className="control solid apply" onClick={() => { onChange(draft); close(); }}>
        {zh ? '应用筛选' : 'Apply filters'} · {draft.length}/{profiles.length}
      </button>
    </Modal>}
  </>;
}
