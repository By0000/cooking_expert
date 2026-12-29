# Screenshot Evidence

The requested browser screenshots are not included in this round because the configured browser automation host was unavailable and the Edge window was not authorized for Computer Use. No placeholder images were created. The visual implementation is in `frontend/src/knowledge-base.jsx`: `ProcessGraph` renders the standard and device SVG graphs, and `.kb-node-editor` renders node editing. The page is available at `/#kb` after starting the project services.

To capture the three evidence images in a browser session:

1. Open `http://127.0.0.1:5173/#kb`.
2. Capture the default knowledge base list.
3. Select “标准工艺”, select a row, and capture the SVG graph with the node editor visible.
4. Select “设备工艺”, select BTBU or Midea, click a node, and capture the SVG graph with the editable property visible.
