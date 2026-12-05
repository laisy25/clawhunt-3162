import React from 'react';
import ReactDOM from 'react-dom/client';
import 'tdesign-react/es/style/index.css';
import App from './App';
import './styles.css';

const mount = document.getElementById('root');
if (!mount) {
  throw new Error('缺少 #root 挂载点');
}

ReactDOM.createRoot(mount).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
