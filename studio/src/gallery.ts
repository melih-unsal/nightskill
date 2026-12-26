// Flows to start with. Each only reads a public page. The links are made and run by studio/gallery.py.
export type Sample = { id: string; title: { en: string; tr: string }; about: { en: string; tr: string }; hosts: string[]; link: string };
export const GALLERY: Sample[] = [];
