import { useState } from 'react';
import { Calendar, Cpu, MessageSquareDot, ShieldAlert, Trophy } from 'lucide-react';
import { CHANGELOG_DATA } from '../data/changelogData';
import type { ChangelogItem } from '../types/benchmark';
import { useI18n } from '../i18n/I18nProvider';
import './archive.css';

const CATEGORIES = ['All', 'Tournaments', 'Model Releases', 'Calibration', 'Infrastructure'] as const;
type Category = (typeof CATEGORIES)[number];

const CATEGORY_NAMES: Record<Category, { en: string; zh: string }> = {
  All: { en: 'All entries', zh: '全部记录' },
  Tournaments: { en: 'Evaluation', zh: '评测' },
  'Model Releases': { en: 'Model releases', zh: '模型发布' },
  Calibration: { en: 'Calibration', zh: '校准' },
  Infrastructure: { en: 'Infrastructure', zh: '基础设施' },
};

function categoryIcon(category: ChangelogItem['category']) {
  switch (category) {
    case 'Tournaments': return <Trophy size={13} aria-hidden="true" />;
    case 'Model Releases': return <MessageSquareDot size={13} aria-hidden="true" />;
    case 'Calibration': return <ShieldAlert size={13} aria-hidden="true" />;
    case 'Infrastructure': return <Cpu size={13} aria-hidden="true" />;
  }
}

export function ChangelogTimeline() {
  const { locale } = useI18n();
  const zh = locale === 'zh-CN';
  const [selectedCategory, setSelectedCategory] = useState<Category>('All');
  const filteredItems = CHANGELOG_DATA
    .filter((item) => selectedCategory === 'All' || item.category === selectedCategory)
    .map((item) => zh && item.zh ? { ...item, ...item.zh } : item);

  return (
    <section className="archive-page archive-log-page">
      <header className="archive-heading archive-log-intro">
        <p className="archive-kicker">{zh ? '版本与项目记录' : 'Release and project record'}</p>
        <h1>{zh ? '更新日志' : 'Changelog'}</h1>
        <p className="archive-deck">
          {zh
            ? '按时间查看评测、模型、校准与工具变化。记录反映当时发布的内容；旧试点和当前公开排行榜分开阅读。'
            : 'Browse evaluation, model, calibration, and tooling updates by date. Entries describe what was published at the time; archived pilots are separate from the current public leaderboard.'}
        </p>
      </header>

      <div className="archive-notice archive-log-note" role="note">
        <strong>{zh ? '如何阅读旧记录' : 'Reading older entries'}</strong>
        <p>
          {zh
            ? '早期试点条目是历史归档，不应视为当前排行榜的成绩或经过完整复核的比较。遇到缺失记录时，页面会直接说明。'
            : 'Early pilot entries are historical notes, not current leaderboard scores or fully verified comparisons. Missing records are called out directly.'}
        </p>
      </div>

      <div className="archive-log-controls" role="group" aria-label={zh ? '按类别筛选更新' : 'Filter updates by category'}>
        <span className="archive-log-controls-label">{zh ? '筛选' : 'Filter'}</span>
        {CATEGORIES.map((category) => (
          <button
            type="button"
            key={category}
            className="archive-filter"
            aria-pressed={selectedCategory === category}
            onClick={() => setSelectedCategory(category)}
          >
            {zh ? CATEGORY_NAMES[category].zh : CATEGORY_NAMES[category].en}
          </button>
        ))}
        <span className="archive-log-count" aria-live="polite">
          {zh ? `${filteredItems.length} 条记录` : `${filteredItems.length} ${filteredItems.length === 1 ? 'entry' : 'entries'}`}
        </span>
      </div>

      <ol className="archive-log-list">
        {filteredItems.map((item) => (
          <li className="archive-log-item" key={item.id}>
            <div className="archive-log-meta">
              <time><Calendar size={12} aria-hidden="true" />{item.date}</time>
              <span className="archive-log-category">{categoryIcon(item.category)} {zh ? CATEGORY_NAMES[item.category].zh : CATEGORY_NAMES[item.category].en}</span>
            </div>
            <article className="archive-log-content">
              <h2>{item.title}</h2>
              <p>{item.summary}</p>
              {item.highlights.length > 0 && <ul>
                {item.highlights.map((highlight, index) => <li key={`${item.id}-${index}`}>{highlight}</li>)}
              </ul>}
              {item.model_tag && <div className="archive-log-tag">
                {zh ? '关联记录：' : 'Related record: '}{item.model_tag}{item.provider ? ` · ${item.provider}` : ''}
              </div>}
              {item.link && <a href={item.link}>{zh ? '查看相关记录' : 'View source notes'}</a>}
            </article>
          </li>
        ))}
      </ol>
    </section>
  );
}
