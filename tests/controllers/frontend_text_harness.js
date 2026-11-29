// Runs the text functions of app/templates/index.html outside a browser, so the
// Python tests can check what the page writes in each language.
//
//   node frontend_text_harness.js <index.html>   < {"lang": "de", "results": [...], "messages": [...]}
//
// Prints JSON: the message ids the page has sentences for; per result the counts,
// the Student Summary HTML and per row the displayed feedback, color and filter;
// the score card and the points to review in their numbered order;
// per message its displayed sentence.
const fs = require('fs');
const vm = require('vm');

const html = fs.readFileSync(process.argv[2], 'utf8');
// The page script, not the small theme script that runs first in <head>
const script = html.split('<script>')
  .map(part => part.split('</script>')[0])
  .find(part => part.includes('const STRINGS'));

// Absorbs every DOM call made while the page script sets itself up
const stub = new Proxy(function () {}, {
  get: (target, prop) => {
    if (prop === Symbol.toPrimitive) return () => '';
    if (prop === Symbol.iterator) return function* () {};
    return stub;
  },
  set: () => true,
  apply: () => stub,
});
const context = vm.createContext({
  console,
  document: {
    getElementById: () => stub,
    querySelectorAll: () => [],
    addEventListener: () => {},
    documentElement: { dataset: {} },
  },
  window: { addEventListener: () => {} },
  matchMedia: () => ({ matches: false, addEventListener: () => {} }),
  localStorage: { getItem: () => null, setItem: () => {} },
});
vm.runInContext(script, context);

const input = JSON.parse(fs.readFileSync(0, 'utf8'));
context.__input = input;
const output = vm.runInContext(`
  const defaultLang = loadLang();  // with nothing stored, as on a first visit
  lang = __input.lang;
  ({
    default_lang: defaultLang,
    message_ids: { en: Object.keys(MESSAGES.en), de: Object.keys(MESSAGES.de) },
    string_keys: { en: Object.keys(STRINGS.en), de: Object.keys(STRINGS.de) },
    results: (__input.results || []).map(data => {
      const log = data.annotated_log || [];
      const actionRows = log.filter(e => e.action !== 'patient_talk' && e.action !== 'cardiac_arrest');
      // The same counting render() does
      const countOf = category => actionRows.filter(e => e.category === category).length;
      const counts = {
        korrekt: countOf('korrekt'),
        flagged: countOf('flagged'),
        notEvaluated: countOf('not_evaluated'),
        noFeedback: countOf('none'),
      };
      counts.total = counts.korrekt + counts.flagged + counts.notEvaluated;
      return {
        counts,
        summary: buildStudentSummary(data, counts),
        feedback: log.map(e => feedbackText(e)),
        row_classes: log.map(e => rowClassFor(e)),
        filter_categories: log.map(e => categoryFor(e)),
        arrest_rows: log.filter(e => e.action === 'cardiac_arrest').map(e => ({ ...e, ...arrestRowDisplay(e, data.arrest) })),
        report_lang: wordReportData(data).lang,
        score_card: scoreCard(data),
        review: reviewOrder(data.findings || []).map(f => ({ number: f.number, group: f.group, row: findingRow(log, f) })),
      };
    }),
    messages: (__input.messages || []).map(m => messagesText([m])),
  })
`, context);
process.stdout.write(JSON.stringify(output));
