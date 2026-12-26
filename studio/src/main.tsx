import { createRoot } from 'react-dom/client';
import '@fontsource-variable/figtree';
import './style.css';
import { App } from './App';
import { StoreProvider } from './store';
import { demoBridge, desktopBridge } from './demo';
import { change } from './settings';
import { setAbout } from './analytics';

change({});
const bridge = window.nightskill ? desktopBridge() : demoBridge();
setAbout({ surface: bridge.surface });
createRoot(document.getElementById('root')!).render(<StoreProvider bridge={bridge}><App /></StoreProvider>);
