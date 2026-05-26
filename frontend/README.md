# 房价整理工作台前端

这是 `pywebview` 桌面窗口内加载的 Vue 3 前端。开发时可以直接运行 Vite，前端会使用 mock API；在真实桌面应用中由 Python 通过 `window.pywebview.api` 提供后端能力。

```bash
npm install
npm run dev
npm run build
```

生产包输出到 `frontend/dist/`，由 `scripts/build_mac_app.py` 打包进 `房价整理工作台.app/Contents/Resources/frontend/dist/`。
