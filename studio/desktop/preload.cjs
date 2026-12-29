const { contextBridge, ipcRenderer, webUtils } = require('electron');

contextBridge.exposeInMainWorld('nightskill', {
  ask: question => ipcRenderer.invoke('ask', question),
  on: listen => { const hear = (_, event) => listen(event); ipcRenderer.on('event', hear); return () => ipcRenderer.removeListener('event', hear); },
  pickTable: () => ipcRenderer.invoke('pick-table'),
  pathOf: file => webUtils.getPathForFile(file),
  open: file => ipcRenderer.invoke('open', file),
  copy: text => ipcRenderer.invoke('copy', text),
  account: () => ipcRenderer.invoke('account'),
  accountConfig: () => ipcRenderer.invoke('account-config'),
  settings: change => ipcRenderer.invoke('settings', change),
  update: what => ipcRenderer.invoke('update', what),
  forgetKey: () => ipcRenderer.invoke('forget-key'),
  kept: () => ipcRenderer.invoke('kept'),
});
