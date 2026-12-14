import { pageHref } from '../data/navigation';
import { zhEnSource } from '../data/zhEnSource';
import { useI18n } from '../i18n/I18nProvider';
import type { ZhEnPreviewArtifact } from '../types/zhEnPreview';

const repo = 'https://github.com/Drlinglong/remis-aventine';

export function Footer({ sources }: { sources: ZhEnPreviewArtifact[] }) {
  const { locale } = useI18n();
  const zh = locale === 'zh-CN';
  return (
    <footer className="colophon">
      <div className="container">
        <div className="footer-grid">
          <div>
            <a className="wordmark" href={pageHref('leaderboard', locale)}>Aventine</a>
            <p>{zh ? '游戏本地化翻译评测，源自 ' : 'Game localization benchmarks from '}
              <a href="https://github.com/Drlinglong/Remis">Remis</a>{zh ? '。' : '.'}</p>
          </div>
          <div>
            <h2>{zh ? '浏览' : 'Explore'}</h2>
            <a href={pageHref('analysis', locale)}>{zh ? '数据分析' : 'Analysis'}</a>
            <a href={pageHref('methodology', locale)}>{zh ? '评测方法' : 'Methodology'}</a>
            <a href={pageHref('leaderboard', locale, true)}>{zh ? '2026 年 8 月快照' : 'August 2026 snapshot'}</a>
            <a href={pageHref('arena', locale)}>{zh ? '9×9 试点存档' : '9×9 pilot archive'}</a>
          </div>
          <div>
            <h2>{zh ? '开发者' : 'Developers'}</h2>
            <a href={repo}>GitHub ↗</a>
            <a href={repo + '/tree/main/src/remis_aventine/schemas'}>JSON Schemas ↗</a>
            <a href={repo + '/issues/6'}>{zh ? '评测协议讨论' : 'Protocol discussion'} ↗</a>
            <a href={repo + '/blob/main/LICENSE'}>AGPL-3.0</a>
          </div>
          <div>
            <h2>{zh ? '原始数据 · JSON' : 'Source data · JSON'}</h2>
            {sources.map((source) => {
              const { filename, date } = zhEnSource(source);
              return <a className="mono" key={filename} href={import.meta.env.BASE_URL + 'data/' + filename} download>{date} ↓</a>;
            })}
          </div>
        </div>
      </div>
    </footer>
  );
}
