const normalize = value => value.normalize("NFKD").replace(/\p{Mark}/gu,"").toLowerCase();

// This is a search of the feature picker, independent of the street tiles.
export function matchingFeatures(visible, query) {
  const terms = normalize(query).split(/\s+/).filter(Boolean);
  if (!terms.length) return visible;
  return visible.filter(({properties:p}) => {
    const text = normalize([p.name, p.id, p.area, p.county].join(" "));
    return terms.every(term => text.includes(term));
  });
}
