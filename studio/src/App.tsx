import { useEffect } from 'react';
import { Bot, Gauge, History, House, Settings as Gear, Plus } from 'lucide-react';
import { useRoute, go } from './route';
import { useText } from './text';
import { useSettings } from './settings';
import { useStore } from './store';
import { Home } from './pages/Home';
import { Flow } from './pages/Flow';
import { Teach } from './pages/Teach';
import { Agents } from './pages/Agents';
import { Copilot, CopilotOnWeb } from './pages/Copilot';
import { Runs } from './pages/Runs';
import { Open } from './pages/Open';
import { Settings } from './pages/Settings';
import { Survey, Welcome } from './pages/Welcome';
import { Repairs } from './pages/Repair';
import { Update } from './pages/Update';
import { Mascot } from './Mascot';

export function App() {
  const [page = '', about, more] = useRoute(), t = useText(), s = useSettings(), { bridge, say } = useStore();
  useEffect(() => { document.title = page === '' ? 'nightskill' : `${t(`nav.${{ teach: 'teach', agents: 'agents', copilot: 'copilot', runs: 'runs', settings: 'settings' }[page] || 'home'}`)} - nightskill`; }, [page, t]);
  useEffect(() => { if (bridge.surface === 'desktop') void window.nightskill!.settings({ lang: s.lang }); }, [bridge, s.lang]);
  if (bridge.surface === 'desktop' && !s.welcomed) return <Welcome />;
  const links: [string, string, typeof House][] = [['teach', t('nav.teach'), Plus], ['', t('nav.home'), House], ...(bridge.surface === 'web' ? [] : [['agents', t('nav.agents'), Bot]] as [string, string, typeof House][]), ['copilot', t('nav.copilot'), Gauge], ['runs', t('nav.runs'), History], ['settings', t('nav.settings'), Gear]];
  const shown = page === 'flow' && about ? <Flow name={about} key={about} /> : page === 'teach' ? <Teach way={about} more={more} key={about} /> : page === 'agents' ? <Agents /> : page === 'copilot' ? (bridge.surface === 'web' ? <CopilotOnWeb /> : <Copilot />) : page === 'runs' ? <Runs /> : page === 'open' ? <Open code={about} key={about} /> : page === 'settings' ? <Settings /> : page === 'hello' ? <Welcome /> : <Home />;
  return (
    <div className="app">
      <nav aria-label="nightskill"><button type="button" className="brand" onClick={() => go('')}><Mascot size={36} awake /><b>nightskill</b></button>
        {links.map(([to, label, Icon]) => <button type="button" key={to} className={to === 'teach' ? 'new' : undefined} aria-current={page === to || (!to && page === 'flow') ? 'page' : undefined} onClick={() => go(to)}><Icon size={20} /><span>{label}</span></button>)}</nav>
      <div className="page">{bridge.surface === 'demo' && <p className="demo">{t('demo.bar')}</p>}<Update />{shown}</div>
      <div className="say" role="status">{say && <span>{say}</span>}</div><Survey />
      {['', 'flow'].includes(page) && <Repairs only={page === 'flow' ? about : ''} />}
    </div>
  );
}
