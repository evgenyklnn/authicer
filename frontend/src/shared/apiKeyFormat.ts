const NAME_RE = /^[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,62}[a-zA-Z0-9])?$/;

export function parseCompositeApiKey(raw: string): { name: string; publicId: string; secretHex: string } {
  const s = raw.trim();
  const i1 = s.indexOf("_");
  const i2 = s.indexOf("_", i1 + 1);
  if (i1 < 0 || i2 < 0) {
    throw new Error("Invalid API key format (expected name_publicId_secret).");
  }
  const name = s.slice(0, i1);
  const publicId = s.slice(i1 + 1, i2);
  const secretHex = s.slice(i2 + 1);
  if (!NAME_RE.test(name) || publicId.length < 8 || publicId.length > 32 || !/^[a-zA-Z0-9]+$/.test(publicId)) {
    throw new Error("Invalid API key format.");
  }
  if (!/^[0-9a-fA-F]{64}$/.test(secretHex)) {
    throw new Error("Invalid API key format.");
  }
  return { name, publicId, secretHex: secretHex.toLowerCase() };
}

export function maskApiKeyDisplay(name: string, publicId: string, secretHint: string): string {
  return `${name}_${publicId}_…${secretHint}`;
}
