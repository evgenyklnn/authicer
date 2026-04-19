/**
 * Фоновое видео для гостевого режима (до входа). Файл из public/.
 */
export function SiteBackdropVideo() {
  return (
    <div className="dc-backdrop" aria-hidden="true">
      <div className="dc-backdrop__media">
        <video
          className="dc-backdrop__video"
          src="/media/cat-dance.mp4"
          autoPlay
          loop
          muted
          playsInline
        />
      </div>
      <div className="dc-backdrop__scrim" />
      <div className="dc-backdrop__vignette" />
    </div>
  );
}
