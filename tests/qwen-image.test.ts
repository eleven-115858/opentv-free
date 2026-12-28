import assert from 'node:assert/strict';
import { mkdtemp, rm } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { test, type TestContext } from 'node:test';
import { ProjectStore } from '../server/projects/store.ts';
import { createWorkflowProviderAdapter, ProviderService } from '../server/providers/store.ts';
import { WorkflowExecutor } from '../server/workflows/executor.ts';
import { compatibleImageSpec } from '../shared/ark-image.ts';
import { makeValidJpeg } from './fixtures/media.ts';

const qwen = { id: 'dashscope', baseUrl: 'https://dashscope.aliyuncs.com/compatible-mode/v1', model: 'qwen-image-3.0-pro' };
const doubao = { id: 'volcengine-ark', baseUrl: 'https://ark.cn-beijing.volces.com/api/v3', model: 'doubao-seedream-4-5-251128' };

async function setup(context: TestContext, channel: typeof qwen) {
  const root = await mkdtemp(path.join(os.tmpdir(), 'opentv-qwen-image-'));
  context.after(() => rm(root, { recursive: true, force: true }));
  const service = new ProviderService(path.join(root, 'config.json'));
  const calls: { url: string; body: Record<string, unknown> }[] = [];
  context.mock.method(globalThis, 'fetch', async (input: string | URL, options: RequestInit) => {
    const url = String(input);
    if (url.endsWith('/models')) return Response.json({ data: [{ id: channel.model }] });
    if (url.startsWith('https://oss.example/')) return new Response(makeValidJpeg(1), { headers: { 'content-type': 'image/jpeg' } });
    calls.push({ url, body: JSON.parse(String(options.body)) });
    if (url.includes('/multimodal-generation/')) {
      return Response.json({ output: { choices: [{ message: { content: [{ type: 'image', image: 'https://oss.example/out.jpg' }] } }] } });
    }
    return Response.json({ data: [{ b64_json: makeValidJpeg(1).toString('base64') }] });
  });
  await service.upsertProvider({ id: channel.id, baseUrl: channel.baseUrl, apiKey: 'mock' });
  return { root, service, calls };
}

for (const [channel, size] of [[qwen, '768x1360'], [doubao, '1584x2816']] as const) {
  test(`${channel.id}: the second picture on the canvas is drawn from the first one`, async context => {
    const { root, service, calls } = await setup(context, channel);
    const store = new ProjectStore(root);
    const executor = new WorkflowExecutor(store, createWorkflowProviderAdapter(service));
    const { project, canvas } = await store.createProject({ name: 'Two shots' });
    const data = { providerId: channel.id, model: channel.model, aspectRatio: '9:16' as const };
    const { node: first } = await store.addNode(project.id, canvas.id, { type: 'image', data: { ...data, prompt: 'shot one' } });
    const { node: second } = await store.addNode(project.id, canvas.id, { type: 'image', data: { ...data, prompt: 'shot two' } });
    await store.connectNodes(project.id, canvas.id, { source: first.id, target: second.id });
    await executor.runWorkflow(project.id, canvas.id, { all: true, concurrency: 1 });
    if (channel === qwen) {
      // dashscope.aliyuncs.com answers 404 on /images/generations, so Qwen goes to the native endpoint.
      type Native = { input: { messages: [{ content: Array<{ image?: string; text?: string }> }] }; parameters: { size: string } };
      const sent = calls.map(call => call.body as unknown as Native);
      assert.deepEqual(calls.map(call => call.url), Array(2).fill('https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation'));
      assert.deepEqual(sent.map(body => body.parameters.size), Array(2).fill(size.replace('x', '*')));
      assert.deepEqual(sent[0].input.messages[0].content, [{ text: 'shot one' }]);
      assert.match(String(sent[1].input.messages[0].content[0].image), /^data:image\/jpeg;base64,/);
      assert.equal(sent[1].input.messages[0].content[1].text, 'shot two');
      return;
    }
    assert.deepEqual(calls.map(call => call.url), Array(2).fill(`${channel.baseUrl}/images/generations`));
    assert.deepEqual(calls.map(call => call.body.size), [size, size]);
    assert.equal(calls[0].body.image, undefined);
    assert.match(String(calls[1].body.image), /^data:image\/jpeg;base64,/);
  });
}

test('qwen image limits follow the documented model limits and stay on Alibaba Cloud hosts', () => {
  const spec = (model: string, count: number, params = {}, base = qwen.baseUrl) => compatibleImageSpec('qwen', base, model, params, count);
  assert.equal(spec('qwen-image-3.0-pro', 3).error, undefined);
  assert.match(spec('qwen-image-3.0-pro', 4).error ?? '', /at most 3/);
  assert.equal(spec('qwen-image-2.1-turbo', 10).error, undefined);
  assert.match(spec('qwen-image-2.1-turbo', 11).error ?? '', /at most 10/);
  assert.equal(spec('qwen-image-3.0', 0, { aspectRatio: '1:1', resolution: '2K' }).size, '2048x2048');
  assert.equal(spec('qwen-image-3.0', 0).size, undefined);
  assert.equal(spec('qwen-image-3.0', 1, {}, 'https://ws-1.cn-beijing.maas.aliyuncs.com/compatible-mode/v1').error, undefined);
  assert.match(spec('qwen-image-3.0', 1, {}, 'https://relay.example/v1').error ?? '', /does not support/);
});

test('Doubao and Qwen are listed out of the box and only need a key', async context => {
  const root = await mkdtemp(path.join(os.tmpdir(), 'opentv-qwen-image-'));
  context.after(() => rm(root, { recursive: true, force: true }));
  context.mock.method(globalThis, 'fetch', async () => Response.json({ data: [{ id: 'qwen-plus' }] }));
  const service = new ProviderService(path.join(root, 'config.json'));
  for (const { id, baseUrl } of [doubao, qwen]) {
    const entry = (await service.listProviders()).find(provider => provider.id === id);
    assert.equal(entry?.baseUrl, baseUrl);
    assert.equal(entry?.enabled, false);
  }
  await service.upsertProvider({ id: qwen.id, apiKey: 'mock' });
  const image = (await service.listModels({ providerId: qwen.id, modality: 'image' })).find(model => model.id === qwen.model);
  assert.ok(image?.supportsReferenceImages);
  assert.equal(image?.capabilities?.maxInputImages, 3);
});
