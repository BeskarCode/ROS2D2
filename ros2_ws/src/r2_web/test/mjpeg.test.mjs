// ROS2D2, created by NandoMadrid (https://www.astromechspain.com/droides/r2-d2-nandomadrid/) · Astromech Spain (https://www.astromechspain.com)
import { test } from 'node:test';
import assert from 'node:assert/strict';

// what mjpeg.js touches when it loads
globalThis.document ??= { addEventListener() {}, visibilityState: 'visible' };
globalThis.location ??= { hostname: 'r2pi' };

test('streams are compressed by default', async () => {
  const { streamUrl } = await import('../www/mjpeg.js');
  assert.equal(streamUrl('/cameras/cam1/image_raw', { host: 'r2' }),
    'http://r2:8081/stream?topic=/cameras/cam1/image_raw&type=ros_compressed&qos_profile=sensor_data');
  assert.equal(streamUrl('/x', { host: 'h', port: 9000, compressed: false }),
    'http://h:9000/stream?topic=/x&qos_profile=sensor_data');
});
