export const FPS = 30;

export const HD = { width: 1920, height: 1080 } as const;
export const VERTICAL = { width: 1080, height: 1920 } as const;
export const SQUARE = { width: 1080, height: 1080 } as const;

/** The Bob short is cut at 24 fps (storyboard: 180 s = 4320 frames). */
// Reels / TikTok play at 30 fps; 24 judders on camera moves on phones.
export const FILM_FPS = 30;
