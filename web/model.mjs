export function fold(value) {
  return String(value).normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase();
}
export function options(data) {
  return [...new Set(data.rows.map(row => row[1].slice(0,4)))].sort().reverse();
}
export const extraKey = 'year';
export function matching(data, query) {
  const terms = fold(query).trim().split(/\s+/).filter(Boolean);
  const stations = new Set();
  data.series.forEach((labels,i) => {
    const hay = fold(labels.join(' '));
    if (terms.every(term => hay.includes(term))) stations.add(i);
  });
  return stations;
}
export function locations(data, query = '') {
  return [...new Set([...matching(data, query)].map(i => data.series[i][0]))]
    .sort((a,b) => a.localeCompare(b, 'en-CA', {numeric:true}));
}
export function channels(data, site) {
  const entries = data.series.filter(row => row[0] === site);
  return entries.map(([,channel,code]) => {
    const short = (channel.startsWith(site+' ') ? channel.slice(site.length+1) : channel)
      .replace(/^Cyclist /, '');
    const repeated = entries.some(([,name,id]) => name === channel && id !== code);
    return [JSON.stringify([channel,code]), repeated ? short+' · '+code : short];
  }).sort((a,b) => a[1].localeCompare(b[1], 'en-CA'));
}
export function search(data, query, year, location = '', channel = '') {
  const stations = matching(data, query);
  const priorByMonth = new Map();
  const rows = [];
  for (const row of data.rows) {
    const [s, month, volume, days] = row;
    if (!stations.has(s)) continue;
    const [name, direction, code] = data.series[s];
    if (location && name !== location) continue;
    if (channel && JSON.stringify([direction,code]) !== channel) continue;
    priorByMonth.set(s+'|'+month, volume/days);
    if (!year || month.slice(0,4) === year) rows.push(row);
  }
  rows.sort((a,b) => b[1].localeCompare(a[1]) || a[0]-b[0]);
  const integer = new Intl.NumberFormat('en-CA',{maximumFractionDigits:0});
  const decimal = new Intl.NumberFormat('en-CA',{minimumFractionDigits:1,maximumFractionDigits:1});
  const cells = rows.map(([s, month, volume, days, calendar]) => {
    const [site, channel, code] = data.series[s];
    return [month,site,channel+' · '+code,integer.format(volume),days+' / '+calendar,decimal.format(volume/days)];
  });
  let summary = 'No counter readings match this search.';
  if (rows.length) {
    const [s,month,volume,days,calendar] = rows[0];
    const [site,channel,code] = data.series[s];
    summary = 'In '+month+', '+site+' recorded approximately '+integer.format(volume)+' passages on '+days+' of '+calendar+' days for '+channel+' ('+code+'), averaging '+decimal.format(volume/days)+' per reporting day.';
    const previous = priorByMonth.get(s+'|'+(Number(month.slice(0,4))-1)+month.slice(4));
    if (previous !== undefined) summary += ' The same series averaged '+decimal.format(previous)+' in that month a year earlier.';
  }
  return {summary, cells};
}
