// Entry point of one app server. measure.mjs forks it once per server, so the
// servers share no memory with each other or with the load generator.
import { startAppInstance } from './server.mjs';

const app = await startAppInstance(JSON.parse(process.argv[2]));
process.on('message', async (msg) => {
  if (msg !== 'stop') return;
  await app.close();
  process.disconnect();
});
process.send('ready');
