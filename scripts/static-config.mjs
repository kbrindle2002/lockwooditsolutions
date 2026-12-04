export function validateStaticConfig(config) {
  if (!Array.isArray(config.routes)) throw Error('Static route list required');
  const seen = new Set();
  for (const rule of config.routes) {
    if (typeof rule.route !== 'string' || !rule.route.startsWith('/')) throw Error('Invalid static route');
    const normalized = rule.route.toLowerCase().replace(/\/+$/, '') || '/';
    if (seen.has(normalized)) throw Error(`Duplicate normalized route: ${rule.route}`);
    seen.add(normalized);
  }
  return 'Static routes have no normalized duplicates';
}
