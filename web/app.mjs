import {matchingFeatures} from "./search.mjs";
import {streetMap} from './streets.mjs';
import {groupArea, recordsFor} from "./model.mjs";
const get = id => document.getElementById(id);
const area = get("area"), feature = get("feature"), detail = get("detail");
const map = L.map("map", {scrollWheelZoom:false}).setView([45.5,-62.6],7);
const tiles = streetMap(map);
map.attributionControl.setPrefix('<a href="https://leafletjs.com">Leaflet</a>');
L.control.scale({imperial:false}).addTo(map);
map.createPane("seams").style.zIndex = 415;
const paths = new Map();
const find = get("find");
let rows = [], visible = [], matches = [], selected = null;
// The side panel and street-tile notice can change the map height independently of the window.
if ("ResizeObserver" in window) {
  new ResizeObserver(() => map.invalidateSize({animate:false})).observe(get("map"));
}
function paint(p, active) {
  if (p.kind === "seam") return {pane:"seams",color:active ? "#082e9a" : "#763b1d",weight:active ? 6 : 3};
  return {color:active ? "#082e9a" : "#785a13",weight:active ? 4 : 1.7,fillColor:active ? "#839dd8" : "#d7a941",fillOpacity:0.45};
}
const layers = L.geoJSON(null,{
  style: f => paint(f.properties,false),
  onEachFeature(f, layer) {
    const p = f.properties;
    paths.set(p.id,layer);
    layer.on("click", () => {
      if (!matches.some(f => f.properties.id === p.id)) {
        find.value = "";
        updateList();
      }
      inspect(p.id,false);
    });
    const label = document.createElement("span"); label.textContent = p.name + " · " + p.area;
    layer.bindTooltip(label);
  }
}).addTo(map);
function inspect(id, zoom) {
  if (selected && paths.has(selected)) paths.get(selected).setStyle(paint(paths.get(selected).feature.properties,false));
  selected = id || null;
  feature.value = id;
  const position = matches.findIndex(f => f.properties.id === id);
  get("prev").disabled = position <= 0;
  get("next").disabled = position + 1 >= matches.length;
  get("next").textContent = position < 0 ? "View first" : "Next";
  get("matches").textContent = position >= 0
    ? (position + 1) + " of " + matches.length
    : matches.length + (matches.length === 1 ? " match" : " matches");
  const layer = paths.get(id);
  if (!layer) {
    detail.textContent = !visible.length ? "Show both layers or choose another coal area to see mapped features."
      : !matches.length ? "No list matches. Try a shorter search or choose a feature on the map."
      : "Choose an outline or seam on the map or from the list. The selected feature will turn blue.";
    return;
  }
  const p = layer.feature.properties;
  layer.setStyle(paint(p,true));
  if (zoom) map.fitBounds(layer.getBounds(),{padding:[25,25], maxZoom:15,animate:false});
  const heading = document.createElement("strong");
  heading.textContent = p.name + " · " + p.area + ". ";
  detail.replaceChildren(heading, (p.kind === "workings" ? p.county + " County. Mapped area " + p.hectares.toLocaleString() + " ha. Provincial plan note: " + p.plans + ". " : "") + "Provincial feature " + p.id + ".");
}
function updateList() {
  matches = matchingFeatures(visible, find.value);
  feature.replaceChildren(new Option(matches.length ? "Choose a feature…" : "No matching features",""),
    ...matches.map(({properties:p}) => new Option(p.name + " · " + p.id + " · " + p.area,p.id)));
  feature.disabled = !matches.length;
  inspect(matches.some(f => f.properties.id === selected) ? selected : "", false);
}
function fitArea() {
  if (visible.length) map.fitBounds(layers.getBounds(),{padding:[22,22],maxZoom:14,animate:false});
}
function draw(changeArea = false) {
  const wasEmpty = !visible.length;
  const records = recordsFor(rows, area.value, ["workings","seam"]);
  for (const kind of ["seam", "workings"]) {
    get(kind+"-count").textContent = records.filter(f => f.properties.kind === kind).length;
  }
  visible = records.filter(f => get(f.properties.kind).checked);
  layers.clearLayers();
  paths.clear();
  layers.addData(visible);
  get("summary").textContent = visible.length + (visible.length === 1 ? " mapped feature" : " mapped features");
  get("fit").disabled = find.disabled = !visible.length;
  get("restore").hidden = !!visible.length;
  if (changeArea) {
    selected = null;
    find.value = "";
  }
  if (changeArea || wasEmpty) fitArea();
  updateList();
}
function step(delta) {
  const next = matches[matches.findIndex(f => f.properties.id === selected) + delta];
  if (next) inspect(next.properties.id, true);
}
async function load() {
  const [m,r] = await Promise.all([fetch("./data/index.json"),fetch("./data/features.geojson.gz")]);
  if (!m.ok || !r.ok) throw Error("Source snapshot unavailable");
  const meta = await m.json();
  const bytes = new Uint8Array(await r.arrayBuffer());
  const file = new Blob([bytes]);
  const stream = bytes[0] === 0x1f && bytes[1] === 0x8b ? file.stream().pipeThrough(new DecompressionStream("gzip")) : file.stream();
  const data = await new Response(stream).json();
  rows = data.features;
  const areas = [...new Set(rows.map(f => groupArea(f.properties.area)))].sort();
  area.replaceChildren(new Option("All mapped areas",""),...areas.map(a=>new Option(a,a)));
  area.value = "Springhill";
  area.addEventListener("change", () => draw(true));
  for (const id of ["seam","workings"]) get(id).addEventListener("change", () => draw());
  get("restore").addEventListener("click", () => {
    get("seam").checked = get("workings").checked = true;
    draw(true);
    find.focus({preventScroll:true});
  });
  find.addEventListener("input", updateList);
  find.addEventListener("keydown", event => {
    if (event.key === "Enter" && !event.isComposing && matches.length) inspect(matches[0].properties.id,true);
  });
  get("next").addEventListener("click", () => step(1));
  get("prev").addEventListener("click", () => step(-1));
  get("fit").addEventListener("click", fitArea);
  get("streets").addEventListener("change", e => e.target.checked ? tiles.addTo(map) : tiles.remove());
  feature.addEventListener("change", () => inspect(feature.value,true));
  get("stamp").textContent = "Nova Scotia Geological Survey · Edition " + meta.edition + " · Retrieved " + meta.retrieved + ". Province-wide, " + meta.seams + " seam segments and " + (meta.count-meta.seams) + " workings outlines.";
  draw(true);
  if (get('streets').checked) tiles.addTo(map);
}
load().catch(() => { get("summary").textContent = "Could not load the provincial map. Reload in a current browser or open the source below."; });
