import { ArrowUpRight } from 'lucide-react';
import { useI18n } from '../i18n/I18nProvider';

export function HeroSection() {
  const { t } = useI18n();
  return (
    <div className="board-voice">
      <div className="kicker">
        <span className="rule" aria-hidden="true" />
        {t('hero.kicker')}
        <a href="https://drlinglong.github.io/Remis/" target="_blank" rel="noreferrer">
          {t('hero.origin')} <strong>Remis</strong><ArrowUpRight size={14} aria-hidden="true" />
        </a>
      </div>
      <h1>{t('hero.titleBefore')}<em>{t('hero.titleEm')}{t('hero.period')}</em></h1>
      <p><span>{t('hero.vision')}</span><span>{t('hero.choice')}</span></p>
    </div>
  );
}
