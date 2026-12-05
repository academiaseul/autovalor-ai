"use client";
export default function Error({ reset }: { error: Error; reset: () => void }) {
  return (
    <div className="rounded-xl border border-dashed border-line p-8 text-center text-mute">
      <p>No pudimos cargar los datos del mercado. El servicio puede estar reiniciándose.</p>
      <button className="btn mt-3" onClick={reset}>Reintentar</button>
    </div>
  );
}
