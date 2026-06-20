import Papa from 'papaparse'

// CSV parser using PapaParse for optional dataset uploads.
// Returns the list of values from the first column (used as record keys),
// skipping a header row when present.
export function parseCsvKeys(text) {
  const parsed = Papa.parse(text, { skipEmptyLines: true })
  if (!parsed.data || parsed.data.length === 0) return []

  const first = parsed.data[0][0]?.toLowerCase() || ''
  const hasHeader = /\b(id|key|title)\b/.test(first)
  const rows = hasHeader ? parsed.data.slice(1) : parsed.data

  return rows.map((row, i) => {
    const firstCol = row[0] ? String(row[0]).trim() : ''
    return firstCol || `row-${i}`
  })
}
