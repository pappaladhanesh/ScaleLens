// Client-side export helpers (JSON + CSV) for forecast results.
// Triggers a browser download without any server round-trip.
function download(filename, text, type) {
  const blob = new Blob([text], { type })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}

export function exportJson(forecast) {
  download(
    `forecast-${forecast.forecast_id}.json`,
    JSON.stringify(forecast, null, 2),
    'application/json',
  )
}

export function exportCsv(forecast) {
  const rows = [forecast.current, ...forecast.projections]
  if (rows.length === 0) return
  const headers = Object.keys(rows[0])
  const lines = [
    headers.join(','),
    ...rows.map((r) => headers.map((h) => r[h]).join(',')),
  ]
  download(
    `forecast-${forecast.forecast_id}.csv`,
    lines.join('\n'),
    'text/csv',
  )
}
