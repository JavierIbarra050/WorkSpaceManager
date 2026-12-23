import json
import sys


def paquetes(ruta):
    with open(ruta, encoding="utf-8") as fichero:
        documento = json.load(fichero)
    versiones = {}
    for paquete in documento["packages"]:
        if any(r["referenceType"] == "purl" for r in paquete.get("externalRefs", [])):
            versiones.setdefault(paquete["name"], set()).add(paquete.get("versionInfo", "?"))
    return {nombre: ", ".join(sorted(v)) for nombre, v in versiones.items()}


def main():
    componente, anterior, nuevo = sys.argv[1], paquetes(sys.argv[2]), paquetes(sys.argv[3])
    cambios = [n for n in sorted(anterior.keys() | nuevo.keys()) if anterior.get(n) != nuevo.get(n)]

    print(f"### Cambios en el SBOM de {componente}\n")
    print(f"{len(anterior)} paquetes antes, {len(nuevo)} ahora.\n")
    if not cambios:
        print("Sin cambios en las dependencias.")
        return
    print("| Paquete | Antes | Ahora |\n|---|---|---|")
    for nombre in cambios:
        print(f"| {nombre} | {anterior.get(nombre, '-')} | {nuevo.get(nombre, '-')} |")


if __name__ == "__main__":
    main()
