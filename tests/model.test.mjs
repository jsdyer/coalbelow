import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {gunzipSync} from "node:zlib";
import {groupArea,recordsFor} from "../web/model.mjs";
const rows = JSON.parse(gunzipSync(readFileSync(new URL("../web/data/features.geojson.gz",import.meta.url)))).features;
const meta = JSON.parse(readFileSync(new URL("../web/data/index.json",import.meta.url)));
test("Snapshot totals match the two mapped layers",()=>{
  assert.equal(rows.length, meta.count);
  assert.equal(recordsFor(rows,"",["seam"]).length,meta.seams);
  assert.ok(rows.every(f=>f.geometry?.coordinates.length));
});
test("Combined Cape Breton seam area retains its component workings",()=>{
  const subset = recordsFor(rows,groupArea("Florence"),["workings"]);
  assert.deepEqual(new Set(subset.map(f=>f.properties.area)),new Set(["Florence","Point Aconi","Sydney Mines"]));
  assert.deepEqual(recordsFor(rows,"Springhill",[]),[]);
});

import {matchingFeatures} from "../web/search.mjs";
test("Picker search uses all terms and retains each individual segment in order", () => {
  const features = [
    {name:"No.1 Seam", area:"Glacé Bay", id:"XYZ-6"},
    {name:"No.1 Seam", area:"Glacé Bay", id:"XYZ-17"},
    {name:"Workings outline", county:"Richmond", area:"Glacé Bay", id:"XYZ-22"}
  ].map(properties => ({properties}));
  assert.deepEqual(matchingFeatures(features,"   "),features);
  assert.deepEqual(matchingFeatures(features," SeAm   glace"),features.slice(0,2));
  assert.deepEqual(matchingFeatures(features,"xyz-17"),[features[1]]);
  assert.deepEqual(matchingFeatures(features,"Richmond bay"),[features[2]]);
  assert.deepEqual(matchingFeatures(features,"Richmond seam"),[]);
  assert.equal(features.length,3);
});
