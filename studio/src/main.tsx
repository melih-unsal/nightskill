import { StrictMode, useEffect, useMemo } from 'react';
import { createRoot } from 'react-dom/client';
import '@fontsource-variable/figtree';
import '@xyflow/react/dist/base.css';
import './style.css';
import { App } from './App';
import { StoreProvider } from './store';
import { demoBridge, desktopBridge } from './demo';
import { change, settings } from './settings';
import { count, setAbout } from './analytics';
import { startAccount, useAccount } from './account';
import { useRoute } from './route';
import { Connect, Consent, Landing } from './pages/Web';

const DEMO_ONLY = import.meta.env.MODE === 'demo';
const from = new URLSearchParams(location.search).get('from');
change(from && !settings().source && /^[\w-]{1,30}$/.test(from) ? { source: from } : {});

function Desktop() {
  const bridge = useMemo(desktopBridge, []);
  useEffect(() => { void (async () => {
    const about = await window.nightskill!.settings();
    setAbout({ surface: 'desktop', version: about.version, system: about.platform });
    if (settings().welcomed) count('app_opened', { first: false, how_heard: settings().source });
    await startAccount('desktop', bridge, about.version);
  })(); }, [bridge]);
  return <StoreProvider bridge={bridge}><App /></StoreProvider>;
}

function Demo() {
  const bridge = useMemo(() => demoBridge(), []);
  return <StoreProvider bridge={bridge}><App /></StoreProvider>;
}

/** The web app: the first page and the demo for everybody, and your own flows when you are signed in. */
function Web() {
  const [page, port, state] = useRoute(), me = useAccount(), demo = page === 'demo' || sessionStorage.getItem('ns.demo') === '1';
  useEffect(() => { setAbout({ surface: 'web', version: 'web' }); count('app_opened', { first: false, how_heard: settings().source }); void startAccount('web', null, 'web'); }, []);
  useEffect(() => { if (page === 'demo') { sessionStorage.setItem('ns.demo', '1'); location.hash = '/'; } }, [page]);
  if (page === 'connect') return <Connect port={port} state={state} />;
  if (me.state === 'in' && me.web) return <><StoreProvider bridge={me.web} key={me.name}><App /></StoreProvider><Consent /></>;
  if (demo) return <Demo />;
  return <><Landing /><Consent /></>;
}

// The address before nightskill.web.app. Only the sign-in of the 1.0.0 app stays there, since that app takes an answer from no other address.
const moved = location.hostname === 'nightskill-agent.web.app' && !location.hash.startsWith('#/connect/');
if (moved) location.replace(`https://nightskill.web.app/${location.search}${location.hash}`);
else createRoot(document.getElementById('root')!).render(<StrictMode>{window.nightskill ? <Desktop /> : DEMO_ONLY ? <Demo /> : <Web />}</StrictMode>);
