import {channels, extraKey, locations, matching, options, search} from './model.mjs';

const byId = id => document.getElementById(id);
const form = byId('search');
const city = byId('city'), query = byId('q'), extra = byId('extra');
const site = byId('site'), channel = byId('channel');
const cached = new Map();
const params = new URLSearchParams(location.search);
let index, data, result, offset = 0, requestId = 0;
const pageSize = 25;
const headings = [...document.querySelectorAll('thead th')].map(th => th.textContent);

async function json(path) {
  const response = await fetch(new URL('./data/'+path+'.json', import.meta.url));
  if (!response.ok) throw Error('Snapshot unavailable');
  return response.json();
}
function paint() {
  byId('summary').textContent = result.summary;
  const rows = result.cells.slice(offset, offset+pageSize).map(cells => {
    const tr = document.createElement('tr');
    cells.forEach((value, i) => {
      const td = document.createElement('td');
      td.dataset.label = headings[i];
      td.textContent = value;
      tr.append(td);
    });
    return tr;
  });
  byId('records').replaceChildren(...rows);
  byId('paging').hidden = result.cells.length <= pageSize;
  byId('range').textContent = (offset+1).toLocaleString()+'–'+Math.min(offset+pageSize,result.cells.length).toLocaleString()+' of '+result.cells.length.toLocaleString();
  byId('prev').disabled = offset === 0;
  byId('next').disabled = offset+pageSize >= result.cells.length;
}
function choices(select, items, selected, all) {
  const entries = items.map(([key,label]) => new Option(label,key));
  if (all) entries.unshift(new Option(all,''));
  // Never silently broaden an old link when a station disappears from a snapshot.
  if (selected && !entries.some(opt => opt.value === selected)) {
    entries.push(new Option('Unavailable in this snapshot',selected));
  }
  select.replaceChildren(...entries);
  select.value = selected || entries[0]?.value || '';
}
function setChannels(selected = '') {
  const items = channels(data, site.value);
  choices(channel, items, selected, !site.value ? 'Choose a location first' :
    items.length === 1 && !selected ? null : 'All at this location');
  channel.disabled = !site.value || channel.options.length <= 1;
}
function setSites(selected = '', direction = '') {
  const names = locations(data, query.value);
  choices(site, names.map(name => [name,name]), selected,
    query.value.trim() ? 'All matches ('+names.length+')' : 'All locations ('+names.length+')');
  setChannels(direction);
}
function apply(updateUrl = true) {
  if (!data) return;
  result = search(data, query.value, extra.value, site.value, channel.value);
  offset = 0;
  paint();
  byId('matches').textContent = result.cells.length.toLocaleString('en-CA')+' monthly readings';
  if (updateUrl) {
    const url = new URL(location.href);
    url.search = '';
    url.searchParams.set('city', city.value);
    if (query.value.trim()) url.searchParams.set('q',query.value.trim());
    if (site.value) url.searchParams.set('site',site.value);
    if (channel.value && channel.options.length > 1) {
      const [name,code] = JSON.parse(channel.value);
      url.searchParams.set('channel',name);
      url.searchParams.set('code',code);
    }
    if (extra.value) url.searchParams.set(extraKey,extra.value);
    history.replaceState(null,'',url);
  }
}
async function loadCity(state = {}, updateUrl = true) {
  const sequence = ++requestId, name = city.value;
  data = null;
  query.value = state.q || '';
  for (const field of [site,channel,query,extra]) field.disabled = true;
  byId('coverage').textContent = 'Loading '+index.cities[name].name+'…';
  byId('records').replaceChildren();
  byId('summary').textContent = byId('matches').textContent = '';
  byId('paging').hidden = true;
  try {
    const loaded = cached.get(name) || await json(name);
    if (requestId !== sequence) return;
    cached.set(name,loaded);
    data = loaded;
    choices(extra, options(data).map(v => [v,v]), state.year, 'All years');
    let location = state.site || '';
    let direction = state.channel && location ? JSON.stringify([state.channel,state.code || '']) : '';
    // Translate old single-counter searches into a visible selection so the
    // visitor can immediately switch stations or directions without clearing text.
    if (!location && query.value.trim()) {
      const ids = [...matching(data,query.value)];
      if (ids.length === 1) {
        const [name,label,code] = data.series[ids[0]];
        location = name;
        direction = channels(data,name).length > 1 ? JSON.stringify([label,code]) : '';
        query.value = '';
      }
    }
    setSites(location, direction);
    for (const field of [site,query,extra]) field.disabled = false;
    const source = index.cities[name];
    byId('coverage').textContent = source.scope+(source.first ? ' Available '+source.first+' to '+source.last+'.' : '');
    if (source.retained) byId('coverage').textContent += ' Historical archive checked '+source.checked_at+'. Vancouver declined the latest hosted download.';
    apply(updateUrl);
  } catch {
    if (requestId === sequence) byId('coverage').textContent = 'This snapshot could not load. Choose Show all to retry or open a saved city result below.';
  }
}
async function start() {
  const [catalogue, defaults] = await Promise.all([json('index'),json('presets')]);
  index = catalogue;
  const requestedCity = params.get('city') || defaults.city;
  city.value = Object.hasOwn(index.cities,requestedCity) ? requestedCity : defaults.city;
  const preset = !['city','q','site',extraKey].some(key => params.has(key));
  city.addEventListener('change', () => loadCity());
  query.addEventListener('input', () => { setSites(); apply(); });
  site.addEventListener('change', () => {
    const name = site.value;
    let selected = '';
    if (name && query.value) {
      const matches = [...matching(data,query.value)].map(i => data.series[i]).filter(row => row[0] === name);
      if (matches.length === 1 && channels(data,name).length > 1) selected = JSON.stringify(matches[0].slice(1));
      query.value = '';
    }
    setSites(name,selected);
    apply();
  });
  channel.addEventListener('change', () => apply());
  extra.addEventListener('change',() => apply());
  form.addEventListener('submit',event => {event.preventDefault(); if (data) apply();});
  byId('clear').onclick = () => loadCity();
  byId('prev').onclick = () => {offset=Math.max(0,offset-pageSize);paint();};
  byId('next').onclick = () => {offset+=pageSize;paint();};
  form.hidden = false;
  await loadCity(preset ? defaults : Object.fromEntries(params), false);
}
start().catch(() => {byId('coverage').textContent = 'The interactive data could not load. The saved city results remain available below.';});
