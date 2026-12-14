import { copyFile, mkdir } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';

const source = fileURLToPath(new URL('../../src/remis_aventine/schemas/v03-zh-en-public-result.schema.json', import.meta.url));
const destinationDirectory = fileURLToPath(new URL('../dist/schemas/', import.meta.url));
const destination = fileURLToPath(new URL('../dist/schemas/v03-zh-en-public-result.schema.json', import.meta.url));

await mkdir(destinationDirectory, { recursive: true });
await copyFile(source, destination);

// The production bundle serves its fonts locally. Ship their OFL notices too.
const licenses = fileURLToPath(new URL('../dist/licenses/', import.meta.url));
await mkdir(licenses, { recursive: true });
for (const family of ['newsreader', 'inter', 'jetbrains-mono']) {
  const notice = new URL('../node_modules/@fontsource-variable/' + family + '/LICENSE', import.meta.url);
  await copyFile(notice, licenses + '/' + family + '.txt');
}
