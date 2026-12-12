// app.js - builds each tab from the PLAYERS array defined in players.js.
// Each tab has its own small function below. Add a new tab by:
//   1. adding a <button> and a <section> in index.html
//   2. writing a render function here and calling it at the bottom.

// ---------- Helpers ----------

const COUNTRY_NAMES = {
  ARG: "Argentina", AUS: "Australia", AUT: "Austria", BEL: "Belgium", BIH: "Bosnia & Herzegovina",
  BOL: "Bolivia", BRA: "Brazil", BUL: "Bulgaria", CAN: "Canada", CHI: "Chile", CHN: "China",
  COL: "Colombia", CRO: "Croatia", CZE: "Czechia", DEN: "Denmark", DOM: "Dominican Republic",
  ECU: "Ecuador", ESP: "Spain", EST: "Estonia", FIN: "Finland", FRA: "France", GBR: "Great Britain",
  GEO: "Georgia", GER: "Germany", GRE: "Greece", HKG: "Hong Kong", HUN: "Hungary", IND: "India",
  IRL: "Ireland", ISR: "Israel", ITA: "Italy", JPN: "Japan", KAZ: "Kazakhstan", KOR: "South Korea",
  LAT: "Latvia", LTU: "Lithuania", LUX: "Luxembourg", MEX: "Mexico", MON: "Monaco", NED: "Netherlands",
  NOR: "Norway", NZL: "New Zealand", PAR: "Paraguay", PER: "Peru", POL: "Poland", POR: "Portugal",
  ROU: "Romania", RSA: "South Africa", RUS: "Russia", SLO: "Slovenia", SRB: "Serbia", SUI: "Switzerland",
  SVK: "Slovakia", SWE: "Sweden", TPE: "Chinese Taipei", TUN: "Tunisia", TUR: "Turkey", UKR: "Ukraine",
  URU: "Uruguay", USA: "United States", UZB: "Uzbekistan", VEN: "Venezuela",
  // Former countries, used in the Open Era tabs.
  TCH: "Czechoslovakia", FRG: "West Germany", SCG: "Serbia and Montenegro",
};

// The ranking source uses 3-letter sports codes; flag images are named by 2-letter ISO codes.
const FLAG_CODES = {
  ARG: "ar", AUS: "au", AUT: "at", BEL: "be", BIH: "ba", BOL: "bo", BRA: "br", BUL: "bg", CAN: "ca",
  CHI: "cl", CHN: "cn", COL: "co", CRO: "hr", CZE: "cz", DEN: "dk", DOM: "do", ECU: "ec", ESP: "es",
  EST: "ee", FIN: "fi", FRA: "fr", GBR: "gb", GEO: "ge", GER: "de", GRE: "gr", HKG: "hk", HUN: "hu",
  IND: "in", IRL: "ie", ISR: "il", ITA: "it", JPN: "jp", KAZ: "kz", KOR: "kr", LAT: "lv", LTU: "lt",
  LUX: "lu", MEX: "mx", MON: "mc", NED: "nl", NOR: "no", NZL: "nz", PAR: "py", PER: "pe", POL: "pl",
  POR: "pt", ROU: "ro", RSA: "za", RUS: "ru", SLO: "si", SRB: "rs", SUI: "ch", SVK: "sk", SWE: "se",
  TPE: "tw", TUN: "tn", TUR: "tr", UKR: "ua", URU: "uy", USA: "us", UZB: "uz", VEN: "ve",
  TCH: "cz", FRG: "de",     // Czechoslovakia used today's Czech flag
};

function countryName(code) {
  return COUNTRY_NAMES[code] || code;
}

// Flag image (from flagcdn.com) with the country name as a hover tooltip.
// Unknown codes fall back to the plain 3-letter code.
function flag(code) {
  const name = countryName(code);
  const iso = FLAG_CODES[code];
  if (!iso) return `<span title="${name}">${code}</span>`;
  return `<img class="flag" src="https://flagcdn.com/w40/${iso}.png"
    srcset="https://flagcdn.com/w80/${iso}.png 2x" width="24" height="18"
    alt="${name}" title="${name}" loading="lazy">`;
}

// 188 -> "6'2\""
function cmToFeetInches(cm) {
  const totalInches = Math.round(cm / 2.54);
  return `${Math.floor(totalInches / 12)}'${totalInches % 12}"`;
}

// Ages are worked out from the birth date ("1997-04-20") on the day the page is viewed,
// so they stay right between ranking updates. A player without a birth date shows "-".
function age(born) {
  const [year, month, day] = born.split("-").map(Number);
  const today = new Date();
  const hadBirthday = today.getMonth() + 1 > month || (today.getMonth() + 1 === month && today.getDate() >= day);
  return today.getFullYear() - year - (hadBirthday ? 0 : 1);
}

function ageLabel(born) {
  return born ? age(born) : "-";
}

// "L" -> a "Left" label, "1H" -> a "One-handed" label; "-" if unknown.
function handLabel(hand) {
  return hand === null ? "-" : hand === "L" ? '<span class="pill">Left</span>' : "Right";
}

function backhandLabel(backhand) {
  return backhand === null ? "-" : backhand === "1H" ? '<span class="pill">One-handed</span>' : "Two-handed";
}

// Optional columns that a tab can add after Height.
const EXTRA_COLUMNS = {
  hand: { title: "Plays", cell: p => handLabel(p.hand) },
  backhand: { title: "Backhand", cell: p => backhandLabel(p.backhand) },
};

// Builds an HTML table from a list of players.
function playersTable(players, extras = []) {
  const columns = extras.map(key => EXTRA_COLUMNS[key]);
  const rows = players.map(p => `
    <tr>
      <td class="num">${p.rank}</td>
      <td>${p.name}</td>
      <td class="center">${flag(p.country)}</td>
      <td class="num">${ageLabel(p.born)}</td>
      <td class="num">${p.height === null ? "-" : p.height + " cm"}</td>
      ${columns.map(c => `<td>${c.cell(p)}</td>`).join("")}
    </tr>`).join("");
  return `
    <div class="table-scroll">
      <table>
        <thead><tr><th class="num">Rank</th><th>Player</th><th class="center">Country</th><th class="num">Age</th><th class="num">Height</th>${columns.map(c => `<th>${c.title}</th>`).join("")}</tr></thead>
        <tbody>${rows}</tbody>
      </table>
    </div>`;
}

// Players with full details. New players that are not in player-details.json yet
// (height is null) still appear by country, but are left out of the other stats.
const COMPLETE = PLAYERS.filter(p => p.height !== null);

function percent(count) {
  return Math.round((count / COMPLETE.length) * 100);
}

// ---------- Tab 1: Top 100 rankings ----------
// Every player in the ranking. Players that are not in player-details.json yet
// (height is null) are shown with "-" for the details.
// The search box above the table filters the rows by name as you type.

// Lower case without accents, so "cerundolo" also finds "Cerúndolo".
function searchKey(text) {
  return text.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().trim();
}

// Hides the Top 100 rows whose player name doesn't contain the typed text.
function setupSearch() {
  const input = document.getElementById("player-search");
  const rows = document.querySelectorAll("#top100 tbody tr");
  const empty = document.getElementById("no-matches");

  const filter = () => {
    const query = searchKey(input.value);
    let matches = 0;
    rows.forEach((row, i) => {
      row.hidden = !searchKey(PLAYERS[i].name).includes(query);
      if (!row.hidden) matches += 1;
    });
    empty.hidden = matches > 0;
  };

  input.addEventListener("input", filter);
  filter(); // the browser may restore typed text after a reload
}

function renderTop100() {
  const rows = PLAYERS.map(p => `
    <tr>
      <td class="num">${p.rank}</td>
      <td>${p.name}</td>
      <td class="center">${flag(p.country)}</td>
      <td class="num">${ageLabel(p.born)}</td>
      <td class="num">${p.height === null ? "-" : p.height + " cm"}</td>
      <td>${handLabel(p.hand)}</td>
      <td>${backhandLabel(p.backhand)}</td>
      <td class="num">${p.points?.toLocaleString("en-US") ?? "-"}</td>
    </tr>`).join("");

  document.getElementById("top100").innerHTML = `
    <div class="card">
      <h2>Top 100 rankings</h2>
      <input type="search" id="player-search" class="search" placeholder="Search players by name"
        aria-label="Search players by name" autocomplete="off">
      <div class="table-scroll">
        <table>
          <thead><tr>
            <th class="num">Rank</th><th>Player</th><th class="center">Country</th>
            <th class="num">Age</th><th class="num">Height</th><th>Plays</th><th>Backhand</th><th class="num">Points</th>
          </tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
      <p id="no-matches" class="muted" hidden>No players match your search.</p>
    </div>`;
}

// ---------- Tab 2: left-handers ----------

function renderLefties() {
  const lefties = COMPLETE.filter(p => p.hand === "L");
  document.getElementById("lefties").innerHTML = `
    <div class="card">
      <div class="big-number">${lefties.length} <span class="muted" style="font-size:1.2rem">of ${COMPLETE.length} (${percent(lefties.length)}%)</span></div>
      <p class="muted">players in the top 100 are left-handed.</p>
    </div>
    <div class="card">
      <h2>Left-handed players</h2>
      ${playersTable(lefties, ["backhand"])}
    </div>`;
}

// ---------- Tab 3: one-handed backhands ----------

function renderOneHanders() {
  const oneHanders = COMPLETE.filter(p => p.backhand === "1H");
  document.getElementById("onehanders").innerHTML = `
    <div class="card">
      <div class="big-number">${oneHanders.length} <span class="muted" style="font-size:1.2rem">of ${COMPLETE.length} (${percent(oneHanders.length)}%)</span></div>
      <p class="muted">players in the top 100 hit a one-handed backhand.</p>
    </div>
    <div class="card">
      <h2>One-handed backhand players</h2>
      ${playersTable(oneHanders, ["hand"])}
    </div>`;
}

// ---------- Tab 4: players by country ----------

function renderCountries() {
  // Group players by country code: { ITA: [player, player...], ... }
  const groups = {};
  PLAYERS.forEach(p => {
    (groups[p.country] = groups[p.country] || []).push(p);
  });

  // Sort by number of players (most first), then alphabetically.
  const sorted = Object.entries(groups).sort((a, b) =>
    b[1].length - a[1].length || countryName(a[0]).localeCompare(countryName(b[0]))
  );

  const maxCount = sorted[0][1].length;

  const rows = sorted.map(([code, players]) => `
    <div class="country-row">
      <div class="country-head">
        <span class="country-name">${flag(code)} ${countryName(code)}</span>
        <div class="bar-track"><div class="bar" style="width:${(players.length / maxCount) * 100}%"></div></div>
        <span class="country-count">${players.length}</span>
      </div>
      <p class="country-players">${players.map(p => `${p.name} (${p.rank})`).join(", ")}</p>
    </div>`).join("");

  document.getElementById("countries").innerHTML = `
    <div class="card">
      <h2>Players in the top 100 by country</h2>
      <p class="muted">${sorted.length} countries represented. Ranking in brackets.</p>
      ${rows}
    </div>`;
}

// ---------- Tab 5: average height ----------

function renderHeight() {
  const total = COMPLETE.reduce((sum, p) => sum + p.height, 0);
  const average = total / COMPLETE.length;

  const byHeight = [...COMPLETE].sort((a, b) => b.height - a.height || a.rank - b.rank);
  const tallest = byHeight.slice(0, 5);
  const shortest = byHeight.slice(-5).reverse();

  const miniList = list => `
    <table><tbody>
      ${list.map(p => `<tr><td>${p.name}</td><td class="num">${p.height} cm</td></tr>`).join("")}
    </tbody></table>`;

  document.getElementById("height").innerHTML = `
    <div class="card">
      <div class="big-number">${average.toFixed(1)} cm</div>
      <p class="muted">average height of the top 100 (about ${cmToFeetInches(average)}).</p>
    </div>
    <div class="two-cols">
      <div class="card"><h2>Tallest 5</h2>${miniList(tallest)}</div>
      <div class="card"><h2>Shortest 5</h2>${miniList(shortest)}</div>
    </div>
    <div class="card">
      <h2>All players, tallest first</h2>
      ${playersTable(byHeight, ["hand", "backhand"])}
    </div>`;
}

// ---------- Average age ----------
// Uses every player in the ranking: birth dates come with the ranking itself.

function renderAge() {
  const panel = document.getElementById("age");
  // Oldest first: an earlier birth date sorts first.
  const byAge = PLAYERS.filter(p => p.born).sort((a, b) => a.born.localeCompare(b.born) || a.rank - b.rank);
  if (!byAge.length) {
    panel.innerHTML = `<div class="card"><p class="muted">Ages will appear after the next ranking update.</p></div>`;
    return;
  }

  // Averaged with fractions of a year, not the whole ages shown in the tables.
  const YEAR_MS = 365.2425 * 24 * 60 * 60 * 1000;
  const average = byAge.reduce((sum, p) => sum + (Date.now() - new Date(p.born)) / YEAR_MS, 0) / byAge.length;

  const miniList = list => `
    <table><tbody>
      ${list.map(p => `<tr><td>${p.name}</td><td class="num">${age(p.born)}</td></tr>`).join("")}
    </tbody></table>`;

  panel.innerHTML = `
    <div class="card">
      <div class="big-number">${average.toFixed(1)} years</div>
      <p class="muted">average age of the top 100.</p>
    </div>
    <div class="two-cols">
      <div class="card"><h2>Oldest 5</h2>${miniList(byAge.slice(0, 5))}</div>
      <div class="card"><h2>Youngest 5</h2>${miniList(byAge.slice(-5).reverse())}</div>
    </div>
    <div class="card">
      <h2>All players, oldest first</h2>
      ${playersTable(byAge, ["hand", "backhand"])}
    </div>`;
}

// ---------- Tab 6: Grand Slam winners (active players) ----------
// Data comes from grand-slams.js. Sorted by total titles; ties are ordered by
// current ATP ranking and share a position (shown as "T5").

function renderSlams() {
  const rows = GRAND_SLAM_WINNERS
    .map(w => {
      // w.rank covers winners ranked outside the top 100.
      return { ...w, atpRank: w.rank ?? null, total: w.ao + w.rg + w.wim + w.uso };
    })
    .sort((a, b) => b.total - a.total || (a.atpRank ?? 999) - (b.atpRank ?? 999));

  const dash = n => n || "-";

  const body = rows.map(w => {
    const firstWithSameTotal = rows.findIndex(r => r.total === w.total);
    const tied = rows.filter(r => r.total === w.total).length > 1;
    const position = (tied ? "T" : "") + (firstWithSameTotal + 1);
    return `
    <tr>
      <td class="num">${position}</td>
      <td>${w.name}</td>
      <td class="center">${flag(w.country)}</td>
      <td class="num">${w.atpRank ?? "-"}</td>
      <td class="num">${dash(w.ao)}</td>
      <td class="num">${dash(w.rg)}</td>
      <td class="num">${dash(w.wim)}</td>
      <td class="num">${dash(w.uso)}</td>
      <td class="num total">${w.total}</td>
    </tr>`;
  }).join("");

  document.getElementById("slams").innerHTML = `
    <div class="card">
      <h2>Active Grand Slam winners</h2>
      <p class="muted">Active men's singles players with at least one Grand Slam title, ranked by titles won.
        AO = Australian Open, RG = Roland Garros, W = Wimbledon, USO = US Open.</p>
      <div class="table-scroll">
        <table>
          <thead><tr>
            <th class="num">#</th><th>Player</th><th class="center">Country</th><th class="num">ATP rank</th>
            <th class="num">AO</th><th class="num">RG</th><th class="num">W</th><th class="num">USO</th><th class="num">Total</th>
          </tr></thead>
          <tbody>${body}</tbody>
        </table>
      </div>
      <p class="muted" style="font-size:0.85rem">Retired champions (Nadal, Murray, Thiem, Wawrinka) are not included.</p>
    </div>`;
}

// ---------- Tab 7: Masters 1000 champions (current year) ----------
// Data comes from masters.js: one entry per tournament, in calendar order, shown
// three per row. Tournaments not played yet have champion: null.

function renderMasters() {
  const cards = MASTERS_1000.map(m => m.champion === null
    ? `<div class="masters-card pending">
         <div class="masters-event">${m.tournament}</div>
         <div class="masters-champion muted">To be played</div>
       </div>`
    : `<div class="masters-card">
         <div class="masters-event">${m.tournament}</div>
         <div class="masters-champion">${m.country ? flag(m.country) + " " : ""}${m.champion}</div>
         ${m.runnerUp ? `<div class="masters-final muted">Final vs ${m.runnerUp}</div>` : ""}
       </div>`
  ).join("");

  document.getElementById("masters").innerHTML = `
    <div class="card">
      <h2>${MASTERS_YEAR} Masters 1000 champions</h2>
      <p class="muted">Singles champions of the nine Masters 1000 tournaments, in calendar order.</p>
      <div class="masters-grid">${cards}</div>
    </div>`;
}

// ---------- Tab 8: Singles titles this year ----------
// Data comes from titles-year.js: every man with at least one singles title this year,
// most titles first, split by tournament level.

function renderYearTitles() {
  const position = positions(YEAR_TITLE_LEADERS, p => p.total);
  const total = YEAR_TITLE_LEADERS.reduce((sum, p) => sum + p.total, 0);
  const cell = n => (n ? n : '<span class="muted">-</span>');
  document.getElementById("yeartitles").innerHTML = `
    <div class="card">
      <h2>${TITLES_YEAR} singles title leaders</h2>
      <p class="muted">${total} singles titles won so far this year by ${YEAR_TITLE_LEADERS.length} players, ordered by titles won.
        GS = Grand Slam, ATP F = ATP Finals, M1000 = Masters 1000.</p>
      <div class="table-scroll">
        <table>
          <thead><tr><th class="num">#</th><th>Player</th><th class="center">Country</th>
            <th class="num">GS</th><th class="num">ATP F</th><th class="num">M1000</th><th class="num">500</th><th class="num">250</th><th class="num">Titles</th></tr></thead>
          <tbody>${YEAR_TITLE_LEADERS.map((p, i) => `
            <tr>
              <td class="num">${position[i]}</td>
              <td>${p.name}</td>
              <td class="center">${flag(p.country)}</td>
              <td class="num">${cell(p.gs)}</td>
              <td class="num">${cell(p.finals)}</td>
              <td class="num">${cell(p.masters)}</td>
              <td class="num">${cell(p.atp500)}</td>
              <td class="num">${cell(p.atp250)}</td>
              <td class="num total">${p.total}</td>
            </tr>`).join("")}
          </tbody>
        </table>
      </div>
    </div>`;
}

// ---------- Open Era tabs ----------
// Data comes from open-era.js.

const SLAMS = [
  { key: "ao", short: "AO", name: "Australian Open" },
  { key: "rg", short: "RG", name: "Roland Garros" },
  { key: "wim", short: "W", name: "Wimbledon" },
  { key: "uso", short: "USO", name: "US Open" },
];

// For a list already sorted by value(item): "1", "2", ... with ties shown as "T5".
function positions(list, value) {
  const values = list.map(value);
  return values.map(v => (values.indexOf(v) !== values.lastIndexOf(v) ? "T" : "") + (values.indexOf(v) + 1));
}

function renderNo1() {
  const rows = [...NO1_WEEKS].sort((a, b) => b.weeks - a.weeks);
  const position = positions(rows, p => p.weeks);
  document.getElementById("no1").innerHTML = `
    <div class="card">
      <h2>Weeks at world No. 1</h2>
      <p class="muted">All ${rows.length} players who have been ranked No. 1 since the ATP rankings began in 1973.</p>
      <div class="table-scroll">
      <table>
        <thead><tr>
          <th class="num">#</th><th>Player</th><th class="center">Country</th>
          <th class="num">Height</th><th>Plays</th><th>Backhand</th><th class="num">Weeks</th>
        </tr></thead>
        <tbody>${rows.map((p, i) => `
          <tr>
            <td class="num">${position[i]}</td>
            <td>${p.name}</td>
            <td class="center">${flag(p.country)}</td>
            <td class="num">${p.height === null ? "-" : p.height + " cm"}</td>
            <td>${handLabel(p.hand)}</td>
            <td>${backhandLabel(p.backhand)}</td>
            <td class="num total">${p.weeks}</td>
          </tr>`).join("")}
        </tbody>
      </table>
      </div>
    </div>`;
}

function renderTitles() {
  // Count each champion's titles. Years are in order, so the country ends up as the latest one.
  const players = {};
  SLAM_CHAMPIONS.forEach(season => SLAMS.forEach(slam => season[slam.key].forEach(([name, country]) => {
    const p = players[name] = players[name] || { name, ao: 0, rg: 0, wim: 0, uso: 0, total: 0 };
    p.country = country;
    p[slam.key] += 1;
    p.total += 1;
  })));

  const rows = Object.values(players).sort((a, b) => b.total - a.total || a.name.localeCompare(b.name));
  const position = positions(rows, p => p.total);
  document.getElementById("titles").innerHTML = `
    <div class="card">
      <h2>Open Era Grand Slam titles</h2>
      <p class="muted">${rows.length} men's singles champions. Only titles won in the Open Era (from 1968) count.
        AO = Australian Open, RG = Roland Garros, W = Wimbledon, USO = US Open.</p>
      <div class="table-scroll">
        <table>
          <thead><tr>
            <th class="num">#</th><th>Player</th><th class="center">Country</th>
            ${SLAMS.map(s => `<th class="num">${s.short}</th>`).join("")}<th class="num">Total</th>
          </tr></thead>
          <tbody>${rows.map((p, i) => `
            <tr>
              <td class="num">${position[i]}</td>
              <td>${p.name}</td>
              <td class="center">${flag(p.country)}</td>
              ${SLAMS.map(s => `<td class="num">${p[s.key] || "-"}</td>`).join("")}
              <td class="num total">${p.total}</td>
            </tr>`).join("")}
          </tbody>
        </table>
      </div>
    </div>`;
}

function renderChampions() {
  const cell = list => list.length
    ? list.map(([name, country]) => `<div class="champion">${flag(country)} ${name}</div>`).join("")
    : '<span class="muted">-</span>';

  const newestFirst = [...SLAM_CHAMPIONS].reverse();
  document.getElementById("champions").innerHTML = `
    <div class="card">
      <h2>Grand Slam champions by year</h2>
      <p class="muted">Every men's singles champion of the Open Era, newest first. "-" means not held or not played yet.
        The 1968 Australian Open was played before the Open Era, and 1977 had two Australian Opens (January, then December).</p>
      <div class="table-scroll">
        <table class="champions-table">
          <thead><tr><th>Year</th>${SLAMS.map(s => `<th>${s.name}</th>`).join("")}</tr></thead>
          <tbody>${newestFirst.map(season => `
            <tr>
              <td class="total">${season.year}</td>
              ${SLAMS.map(s => `<td>${cell(season[s.key])}</td>`).join("")}
            </tr>`).join("")}
          </tbody>
        </table>
      </div>
    </div>`;
}

// ---------- Olympics and ATP Finals ----------
// Data comes from finals.js.

// Fills a tab with one row per edition, newest first.
function renderFinals(id, title, intro, finals) {
  // Unlike the champions-by-year table, names may wrap, so all three columns fit on a phone.
  const player = (name, country) => `${flag(country)} ${name}`;
  document.getElementById(id).innerHTML = `
    <div class="card">
      <h2>${title}</h2>
      <p class="muted">${intro}</p>
      <div class="table-scroll">
        <table>
          <thead><tr><th>Year</th><th>Champion</th><th>Finalist</th></tr></thead>
          <tbody>${[...finals].reverse().map(f => `
            <tr>
              <td class="total">${f.year}</td>
              <td>${player(f.champion, f.country)}</td>
              <td>${player(f.finalist, f.finalistCountry)}</td>
            </tr>`).join("")}
          </tbody>
        </table>
      </div>
    </div>`;
}

function renderOlympics() {
  renderFinals("olympics", "Olympic champions",
    "Men's singles gold and silver medallists since tennis returned to the Olympic Games in 1988, newest first.",
    OLYMPIC_FINALS);
}

function renderAtpFinals() {
  renderFinals("atpfinals", "ATP Finals champions",
    "Singles finals of the season-ending championship since 1970, newest first, including its earlier names such as the Masters Grand Prix and the Tennis Masters Cup.",
    ATP_FINALS);
}

// ---------- Career Slams ----------
// Worked out from open-era.js and finals.js, so it updates whenever they do.

// The first year each player won each title: { "Andre Agassi": { country, won: { ao: 1995, ... } } }
function firstWins() {
  const players = {};
  const add = (name, country, key, year) => {
    const p = players[name] = players[name] || { name, country, won: {} };
    p.won[key] = Math.min(year, p.won[key] ?? year);
  };
  SLAM_CHAMPIONS.forEach(season => SLAMS.forEach(slam =>
    season[slam.key].forEach(([name, country]) => add(name, country, slam.key, season.year))));
  OLYMPIC_FINALS.forEach(f => add(f.champion, f.country, "gold", f.year));
  ATP_FINALS.forEach(f => add(f.champion, f.country, "finals", f.year));
  return Object.values(players);
}

function renderCareerSlams() {
  const grand = SLAMS.map(s => ({ key: s.key, title: s.short }));
  const golden = [...grand, { key: "gold", title: "Olympics" }];
  const levels = [
    { title: "Career Grand Slam", needs: grand,
      intro: "Won all four Grand Slam tournaments at least once." },
    { title: "Career Golden Slam", needs: golden,
      intro: "A Career Grand Slam plus Olympic singles gold." },
    { title: "Career Super Slam", needs: [...golden, { key: "finals", title: "ATP Finals" }],
      intro: "A Career Golden Slam plus the ATP Finals." },
  ];
  const players = firstWins();

  const card = ({ title, needs, intro }) => {
    // The year the set was completed is the latest of the first wins.
    const rows = players
      .filter(p => needs.every(n => p.won[n.key]))
      .map(p => ({ ...p, completed: Math.max(...needs.map(n => p.won[n.key])) }))
      .sort((a, b) => a.completed - b.completed || a.name.localeCompare(b.name));
    return `
      <div class="card">
        <h2>${title}</h2>
        <p class="muted">${intro} ${rows.length} ${rows.length === 1 ? "player" : "players"}.</p>
        <div class="table-scroll">
          <table class="champions-table">
            <thead><tr><th>Player</th>${needs.map(n => `<th class="num">${n.title}</th>`).join("")}<th class="num">Completed</th></tr></thead>
            <tbody>${rows.map(p => `
              <tr>
                <td>${flag(p.country)} ${p.name}</td>
                ${needs.map(n => `<td class="num">${p.won[n.key]}</td>`).join("")}
                <td class="num total">${p.completed}</td>
              </tr>`).join("")}
            </tbody>
          </table>
        </div>
      </div>`;
  };

  document.getElementById("careerslams").innerHTML = `
    <div class="card">
      <p class="muted">Men's singles titles of the Open Era only. Each column shows the year the player first won that title.
        AO = Australian Open, RG = Roland Garros, W = Wimbledon, USO = US Open.</p>
    </div>
    ${levels.map(card).join("")}`;
}

// ---------- Year-end No. 1, title leaders and Davis Cup ----------
// Data comes from history.js.

// Height, handedness and backhand columns of the two player lists.
const DETAIL_HEADS = '<th class="num">Height</th><th>Plays</th><th>Backhand</th>';

function detailCells(p) {
  return `<td class="num">${p.height === null ? "-" : p.height + " cm"}</td>
    <td>${handLabel(p.hand)}</td>
    <td>${backhandLabel(p.backhand)}</td>`;
}

function renderYearEnd() {
  document.getElementById("yearend").innerHTML = `
    <div class="card">
      <h2>Year-end world No. 1</h2>
      <p class="muted">The player ranked No. 1 at the end of each season since the ATP rankings began in 1973, newest first.</p>
      <div class="table-scroll">
        <table>
          <thead><tr><th>Year</th><th>Player</th><th class="center">Country</th>${DETAIL_HEADS}</tr></thead>
          <tbody>${[...YEAR_END_NO1].reverse().map(p => `
            <tr>
              <td class="total">${p.year}</td>
              <td>${p.name}</td>
              <td class="center">${flag(p.country)}</td>
              ${detailCells(p)}
            </tr>`).join("")}
          </tbody>
        </table>
      </div>
    </div>`;
}

function renderLeaders() {
  const position = positions(TITLE_LEADERS, p => p.titles);
  document.getElementById("leaders").innerHTML = `
    <div class="card">
      <h2>Open Era title leaders</h2>
      <p class="muted">The ${TITLE_LEADERS.length} men with 25 or more singles titles in the Open Era (from 1968), ordered by titles won.</p>
      <div class="table-scroll">
        <table>
          <thead><tr><th class="num">#</th><th>Player</th><th class="center">Country</th>${DETAIL_HEADS}<th class="num">Titles</th></tr></thead>
          <tbody>${TITLE_LEADERS.map((p, i) => `
            <tr>
              <td class="num">${position[i]}</td>
              <td>${p.name}</td>
              <td class="center">${flag(p.country)}</td>
              ${detailCells(p)}
              <td class="num total">${p.titles}</td>
            </tr>`).join("")}
          </tbody>
        </table>
      </div>
    </div>`;
}

function renderDavisCup() {
  const team = code => `${flag(code)} ${countryName(code)}`;
  document.getElementById("daviscup").innerHTML = `
    <div class="card">
      <h2>Davis Cup champions</h2>
      <p class="muted">Finals of the men's team competition since 1968, newest first. Contract professionals were only admitted from 1973.</p>
      <div class="table-scroll">
        <table class="champions-table">
          <thead><tr><th>Year</th><th>Champion</th><th>Finalist</th><th class="num">Score</th></tr></thead>
          <tbody>${[...DAVIS_CUP_FINALS].reverse().map(f => `
            <tr>
              <td class="total">${f.year}</td>
              <td>${team(f.winner)}</td>
              <td>${team(f.runnerUp)}</td>
              <td class="num">${f.score}</td>
            </tr>`).join("")}
          </tbody>
        </table>
      </div>
    </div>`;
}

// ---------- Tab switching ----------

function setupTabs() {
  const buttons = document.querySelectorAll(".tabs button");
  const panels = document.querySelectorAll(".panel");

  buttons.forEach(button => {
    button.addEventListener("click", () => {
      buttons.forEach(b => b.classList.toggle("active", b === button));
      panels.forEach(p => p.classList.toggle("active", p.id === button.dataset.tab));
    });
  });
}

// ---------- Dark mode ----------
// The choice is remembered in the visitor's browser.

function setupThemeToggle() {
  const button = document.getElementById("theme-toggle");
  const root = document.documentElement;

  // The icon shows what a click will switch to.
  const showState = () => {
    const dark = root.dataset.theme === "dark";
    button.textContent = dark ? "\u2600\uFE0F" : "\u{1F319}";
    button.title = dark ? "Switch to light mode" : "Switch to dark mode";
    button.setAttribute("aria-label", button.title);
  };

  button.addEventListener("click", () => {
    const theme = root.dataset.theme === "dark" ? "light" : "dark";
    root.dataset.theme = theme;
    try { localStorage.setItem("theme", theme); } catch (e) {}
    showState();
  });
  showState();
}

// ---------- Header date ----------

function renderMeta() {
  const el = document.getElementById("updated");
  if (el) el.textContent = `rankings dated ${LAST_UPDATED}`;
}

// ---------- Start ----------
// Each step runs on its own, so one problem can't blank the whole page.

[renderMeta, renderTop100, setupSearch, renderLefties, renderOneHanders, renderCountries, renderHeight, renderAge, renderSlams, renderMasters, renderYearTitles, renderNo1, renderTitles, renderChampions, renderOlympics, renderAtpFinals, renderCareerSlams, renderYearEnd, renderLeaders, renderDavisCup, setupTabs, setupThemeToggle]
  .forEach(step => {
    try {
      step();
    } catch (error) {
      console.error(`${step.name} failed:`, error);
    }
  });
