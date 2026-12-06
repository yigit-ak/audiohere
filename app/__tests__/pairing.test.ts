import {parsePairingUri} from '../src/pairing';

const T = 'R4AB5LOAOIEXSNJUM3LX3BSDWY';

test('valid', () => {
  expect(parsePairingUri(`audiohere://192.168.1.5:47800?token=${T}&v=1`)).toEqual({
    host: '192.168.1.5',
    port: 47800,
    token: T,
  });
});

test('wrong scheme', () => {
  expect(parsePairingUri(`http://192.168.1.5:47800?token=${T}&v=1`)).toBeNull();
});

test('missing or bad token', () => {
  expect(parsePairingUri('audiohere://192.168.1.5:47800?v=1')).toBeNull();
  expect(parsePairingUri('audiohere://192.168.1.5:47800?token=ABC&v=1')).toBeNull();
});

test('bad version', () => {
  expect(parsePairingUri(`audiohere://h:47800?token=${T}&v=2`)).toBeNull();
});

test('bad port', () => {
  expect(parsePairingUri(`audiohere://h:0?token=${T}&v=1`)).toBeNull();
  expect(parsePairingUri(`audiohere://h:70000?token=${T}&v=1`)).toBeNull();
});
