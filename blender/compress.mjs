/**
 * Draco-compresses a model exported with `bake_export.py --draco 0`.
 *   npm i --no-save @gltf-transform/core @gltf-transform/extensions draco3dgltf
 *   node blender/compress.mjs raw.glb public/models/room.glb
 */
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS, KHRDracoMeshCompression } from '@gltf-transform/extensions';
import draco from 'draco3dgltf';

const [, , source, out] = process.argv;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({
  'draco3d.encoder': await draco.createEncoderModule(),
  'draco3d.decoder': await draco.createDecoderModule(),
});
const doc = await io.read(source);
doc.createExtension(KHRDracoMeshCompression).setRequired(true).setEncoderOptions({
  method: KHRDracoMeshCompression.EncoderMethod.EDGEBREAKER,
  quantizationBits: { POSITION: 14, TEX_COORD: 12 },
});
await io.write(out, doc);
