// One bounded, offline worker per upload. No URLs, cache or image paths.
const fs = require('node:fs');
const { createHash } = require('node:crypto');
const { createWorker, PSM } = require('tesseract.js');
const hashes = {
  eng: '45b4cb346724ac1774f1c36f42f182b887bcdb28ebe63e6fff90ac41f3fcff91',
  hin: 'f3b6a0d320df38d886178cdd727b90dbf9df3db053adb32bd9cf73f0463cda07',
  kan: '3ce2f873f3a8371e82a85c204fcfae1635e01b5796be26df0610e6916cb54cf0',
};
async function read() {
  const langPath = require('node:path').join(__dirname, '..', 'tmp', 'ocr');
  fs.mkdirSync(langPath, {recursive:true});
  const langs = process.argv.slice(2).map(code => {
    if (!Object.hasOwn(hashes, code)) throw Error();
    const data = fs.readFileSync(require.resolve('@tesseract.js-data/' + code + '/4.0.0_best_int/' + code + '.traineddata.gz'));
    if (createHash('sha256').update(data).digest('hex') !== hashes[code]) throw Error();
    const dest = langPath + '/' + code + '.traineddata.gz';
    if (!fs.existsSync(dest) || !fs.readFileSync(dest).equals(data)) fs.writeFileSync(dest, data);
    return code;
  });
  const worker = await createWorker(langs, 1, { cacheMethod: 'none', langPath });
  try {
    await worker.setParameters({ tessedit_pageseg_mode: PSM.SPARSE_TEXT });
    const {data} = await worker.recognize(fs.readFileSync(0), {}, {blocks: true});
    const rows = (data.blocks || []).flatMap(b => b.paragraphs.flatMap(p => p.lines))
      .slice(0, 64).map(({text, confidence, bbox}) => ({text, confidence, bbox}));
    process.stdout.write(JSON.stringify(rows));
  } finally { await worker.terminate(); }
}
read().catch(() => process.exit(1));
