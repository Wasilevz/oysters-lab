// Self-check of the SigV4 key derivation used by r2Put, against AWS's published example
// (docs: "Examples of how to derive a signing key for Signature Version 4").
import assert from 'node:assert';
import { sigV4Key } from '../api/_lib.js';
assert.equal(sigV4Key('wJalrXUtnFEMI/K7MDENG+bPxRfiCYEXAMPLEKEY', '20120215', 'us-east-1', 'iam').toString('hex'),
  'f4780e2d9f65fa895f9c67b32ce1baf0b0d8a43505a000a1a9e090d414db404d');
console.log('sigV4Key ok');
