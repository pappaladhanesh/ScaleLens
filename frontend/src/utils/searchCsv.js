import Papa from 'papaparse'

// Parse a CSV into documents for the Search Engine module.
// Expects columns title,body (header optional). Falls back gracefully:
// a single-column CSV is treated as titles with empty bodies.
export function parseCsvDocuments(text) {
  const parsed = Papa.parse(text, { skipEmptyLines: true })
  if (!parsed.data || parsed.data.length === 0) return []

  const headerCol = parsed.data[0][0]?.toLowerCase() || ''
  const hasHeader = /\b(title|body|description)\b/.test(headerCol)
  const rows = hasHeader ? parsed.data.slice(1) : parsed.data

  return rows.map(row => {
    const title = row[0] ? String(row[0]).trim() : ''
    const body = row.slice(1).join(',').trim() || ''
    return { title, body }
  })
}
