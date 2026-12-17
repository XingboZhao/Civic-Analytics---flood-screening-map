/** URL for a file in `public/`, relative when the site is built for a static host. */
export function publicUrl(path) {
  const clean = String(path || '').replace(/^\.?\//, '');
  const base = import.meta.env.BASE_URL || '/';
  if (base === './' || base === '.') return `./${clean}`;
  const prefix = base.endsWith('/') ? base : `${base}/`;
  return `${prefix}${clean}`;
}
