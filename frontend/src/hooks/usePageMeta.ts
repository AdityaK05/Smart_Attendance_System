import { useEffect } from 'react';

interface PageMetaOptions {
  title: string;
  description: string;
  noIndex?: boolean;
  canonicalPath?: string;
}

const SITE_URL = (import.meta.env.VITE_SITE_URL || 'https://smartattend.example.edu').replace(/\/+$/, '');

function upsertMeta(selector: string, attrs: Record<string, string>) {
  let el = document.head.querySelector(selector);
  if (!el) {
    el = document.createElement('meta');
    document.head.appendChild(el);
  }
  Object.entries(attrs).forEach(([k, v]) => el!.setAttribute(k, v));
}

export function usePageMeta({ title, description, noIndex = true, canonicalPath }: PageMetaOptions) {
  useEffect(() => {
    document.title = title;
    upsertMeta('meta[name="description"]', { name: 'description', content: description });
    upsertMeta('meta[name="robots"]', {
      name: 'robots',
      content: noIndex ? 'noindex, nofollow' : 'index, follow',
    });

    if (canonicalPath) {
      let link = document.head.querySelector('link[rel="canonical"]');
      if (!link) {
        link = document.createElement('link');
        link.setAttribute('rel', 'canonical');
        document.head.appendChild(link);
      }
      link.setAttribute('href', `${SITE_URL}${canonicalPath}`);
    }
  }, [title, description, noIndex, canonicalPath]);
}
