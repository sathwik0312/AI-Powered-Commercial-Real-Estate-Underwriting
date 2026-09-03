// Pre-loaded public demo scenarios. Both pair against the same synthetic OM
// (data/sable_creek_om.pdf) — only the rent roll changes. Every file behind
// these sample IDs was verified self-created/synthetic, not sourced from
// the web, before being wired in here (see /api/samples on the backend).

export const SAMPLE_SCENARIOS = [
  {
    id: 'matched',
    label: 'Run Sample Deal',
    description: 'Sable Creek Apartments — clean, reconciled data through the full DCF model',
    om: { sampleId: 'sable_creek_om', filename: 'sable_creek_om.pdf', mimeType: 'application/pdf' },
    rentRoll: {
      sampleId: 'sable_creek_rr_matched',
      filename: 'sable_creek_rent_roll.xlsx',
      mimeType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    },
  },
  {
    id: 'discrepancy',
    label: 'Run Discrepancy Demo',
    description: 'Same OM, a rent roll that doesn’t match it — watch the Auditor catch it and halt',
    om: { sampleId: 'sable_creek_om', filename: 'sable_creek_om.pdf', mimeType: 'application/pdf' },
    rentRoll: {
      sampleId: 'sable_creek_rr_mismatched',
      filename: 'sable_creek_rent_roll_mismatched.xlsx',
      mimeType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    },
  },
];
