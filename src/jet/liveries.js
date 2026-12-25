/**
 * Livery candidates for the jet. Each entry drives a MeshPhysicalMaterial
 * for the skin, plus the canopy treatment.
 *  - color / metalness / roughness / clearcoat : skin paint
 *  - mottle : strength of the low-frequency roughness variation (worn coating)
 *  - canopy : 'gold' (metallised gold tint) or 'smoke' (dark smoked glass)
 */
export const LIVERIES = {
  'stealth-grey': {
    label: 'Gris furtif',
    color: '#7d848c', metalness: 0.28, roughness: 0.52, clearcoat: 0.0, mottle: 0.35,
    canopy: 'gold',
  },
  gunmetal: {
    label: 'Gris acier',
    color: '#4c525a', metalness: 0.72, roughness: 0.34, clearcoat: 0.15, mottle: 0.3,
    canopy: 'gold',
  },
  'smoked-titanium': {
    label: 'Titane fumé',
    color: '#6a6f77', metalness: 1.0, roughness: 0.2, clearcoat: 0.0, mottle: 0.25,
    canopy: 'smoke',
  },
  'black-matte': {
    label: 'Noir mat',
    color: '#141518', metalness: 0.12, roughness: 0.72, clearcoat: 0.0, mottle: 0.4,
    canopy: 'smoke',
  },
  'black-satin': {
    label: 'Noir satiné',
    color: '#0e0f12', metalness: 0.45, roughness: 0.38, clearcoat: 0.35, clearcoatRoughness: 0.3, mottle: 0.3,
    canopy: 'gold',
  },
  'black-gloss': {
    label: 'Noir laqué',
    color: '#060607', metalness: 0.0, roughness: 0.14, clearcoat: 1.0, clearcoatRoughness: 0.04, mottle: 0.15,
    canopy: 'smoke',
  },
};
