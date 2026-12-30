// 브러시쨩: a picture that sits between the drawing node and the XY lab. It has no plugs and is never sent with
// a drawing, so deleting it changes nothing. A saved workflow gets her once, where there is free room.
import { app } from "../../scripts/app.js";
import { t } from "./i18n.js";

const TYPE = "FrameForgeMascot", SHAPE = 1515 / 702;
const nodesOf = type => (app.graph?.nodes ?? app.graph?._nodes ?? []).filter(n => n.type === type);

function setUp(node) {
  const picture = Object.assign(document.createElement("img"), { src: new URL("./brush.png", import.meta.url).href, alt: t("브러시쨩"), draggable: false, className: "ff-mascot" });
  const widget = node.addDOMWidget("picture", "FF_MASCOT", picture, { serialize: false, hideOnZoom: false, getMinHeight: () => 100, margin: 0 });
  widget.serialize = false;
  node.widgets_start_y = 0;
  node.color = node.bgcolor = node.boxcolor = "transparent";
  node.onDrawBackground = () => {};
  const configured = node.onConfigure;
  node.onConfigure = function (...args) {
    configured?.apply(this, args);
    node.color = node.bgcolor = node.boxcolor = "transparent";
  };
}

// One 브러시쨩 per workflow, only where she covers nothing. graph.extra remembers it, so a deleted one stays deleted.
function invite() {
  const graph = app.graph, draw = nodesOf("FrameForgeDraw")[0], xy = nodesOf("FrameForgeXY")[0];
  if (!draw || !xy || nodesOf(TYPE).length || graph.extra?.frameforge_mascot) return;
  if (nodesOf("FrameForgeDraw").some(n => /moss/i.test(n.widgets?.find(w => w.name === "data")?.value ?? ""))) return;  // the MOSS desk stays as it is
  const from = draw.pos[0] + draw.size[0], width = Math.min(240, xy.pos[0] - from - 40);
  if (width < 150) return;
  const height = Math.round(width * SHAPE), x = from + (xy.pos[0] - from - width) / 2, y = draw.pos[1] + draw.size[1] - height;
  const covers = (graph.nodes ?? graph._nodes).some(n => x < n.pos[0] + n.size[0] && x + width > n.pos[0] && y < n.pos[1] + n.size[1] && y + height > n.pos[1] - 30);
  if (covers) return;
  const node = window.LiteGraph.createNode(TYPE);
  if (!node) return;
  node.pos = [x, y];
  graph.add(node);
  node.setSize([width, height]);
  (graph.extra ??= {}).frameforge_mascot = true;
}

app.registerExtension({
  name: "FrameForge.Mascot",
  setup() {
    document.head.append(Object.assign(document.createElement("style"), { textContent: `
img.ff-mascot { display: block; width: 100%; height: 100%; object-fit: contain; object-position: bottom; pointer-events: none; user-select: none; }
.lg-node:has(img.ff-mascot), .lg-node:has(img.ff-mascot) * { background: transparent !important; border-color: transparent !important; box-shadow: none !important; }
.lg-node:has(img.ff-mascot) .lg-node-header { visibility: hidden; }` }));
  },
  beforeRegisterNodeDef(nodeType, nodeData) {
    if (nodeData.name !== TYPE) return;
    nodeType.title_mode = window.LiteGraph.NO_TITLE;
    const created = nodeType.prototype.onNodeCreated;
    nodeType.prototype.onNodeCreated = function () {
      created?.apply(this, arguments);
      this.isVirtualNode = true;  // left out of what is sent to draw
      setUp(this);
      this.setSize([240, Math.round(240 * SHAPE)]);
    };
  },
  afterConfigureGraph() {
    requestAnimationFrame(invite);  // after the other nodes have their sizes
  },
});
