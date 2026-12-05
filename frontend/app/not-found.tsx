import Link from "next/link";
export default function NotFound() {
  return <div className="rounded-xl border border-dashed border-line p-8 text-center text-mute">No encontramos esa página o vehículo. <Link href="/buscar">Volver a la búsqueda</Link></div>;
}
