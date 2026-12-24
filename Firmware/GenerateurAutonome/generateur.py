import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tkinter as tk
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from tkinter import filedialog, messagebox, ttk

# name, label, default, minimum, maximum
SETTINGS = (
    ("up", "Courant maximal en montée (A)", "5", "0.1", "99.9"),
    ("down", "Courant maximal en descente (A)", "5", "0.1", "99.9"),
    ("confirm", "Dépassement continu avant arrêt (ms)", "15", "1", "255"),
    ("up_time", "Temps de secours en montée (s)", "8", "0.1", "65.5"),
    ("down_time", "Temps de secours en descente (s)", "8", "0.1", "65.5"),
    ("normal", "Courant normal en course (A)", "2", "0.1", "99.9"),
    ("travel", "Temps de descente mesuré (s)", "6", "0.1", "65.5"),
)


def settings(fields):
    values = {}
    for name, label, _, minimum, maximum in SETTINGS:
        raw = fields[name].get().strip().replace(",", ".")
        try:
            value = Decimal(raw)
        except InvalidOperation:
            value = Decimal("NaN")
        step = Decimal("1") if name == "confirm" else Decimal("0.1")
        if (not value.is_finite() or not Decimal(minimum) <= value <= Decimal(maximum)
                or value % step):
            unit = "un entier" if name == "confirm" else "un nombre avec au plus une décimale"
            raise ValueError(f"{label}\nSaisis {unit} entre {minimum} et {maximum}.")
        values[name] = value
    return values


def defines(values):
    def adc(current):
        return int((current * Decimal("10.24")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))

    return {
        "OVERCURRENT_UP_ADC": adc(values["up"]),
        "OVERCURRENT_DOWN_ADC": adc(values["down"]),
        "OVERCURRENT_MS": int(values["confirm"]),
        "MAX_RUN_UP_MS": int(values["up_time"] * 1000),
        "MAX_RUN_DOWN_MS": int(values["down_time"] * 1000),
    }


def compile_hex(bundle, values):
    source = (bundle / "antenne_banc_5A.c").read_bytes()
    options = {
        "capture_output": True,
        "text": True,
        "errors": "replace",
        "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0),
        "check": True,
        "timeout": 30,
    }
    compiler_flags = [f"-D{name}={value}" for name, value in defines(values).items()]
    with tempfile.TemporaryDirectory() as work:
        (Path(work) / "firmware.c").write_bytes(source)
        if os.name == "nt":
            compiler = bundle / "compilateur"
            environment = {name: value for name, value in os.environ.items()
                           if not name.upper().startswith("NODE_")}
            subprocess.run(
                [str(compiler / "node.exe"), "--no-addons", str(compiler / "compiler_avr.cjs"),
                 str(compiler), "firmware.c", "firmware.hex", *compiler_flags],
                cwd=work, env=environment, **options,
            )
        else:
            tools = bundle / "avr-tools" / "bin"
            subprocess.run(
                [str(tools / "avr-gcc"), "-mmcu=attiny85", "-std=c11",
                 "-Os", "-Wall", "-Wextra", "-Werror", *compiler_flags,
                 "firmware.c", "-o", "firmware.elf"],
                cwd=work, **options,
            )
            subprocess.run(
                [str(tools / "avr-objcopy"), "-O", "ihex", "-R", ".eeprom",
                 "firmware.elf", "firmware.hex"],
                cwd=work, **options,
            )
        return (Path(work) / "firmware.hex").read_bytes()


def save_hex(destination, firmware):
    # Finish in the same directory as the destination so replacement is atomic.
    with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as pending:
        temporary = Path(pending.name)
    try:
        temporary.write_bytes(firmware)
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)


class Generator:
    def __init__(self, window, bundle):
        self.window = window
        self.bundle = bundle
        self.fields = {}
        window.title("AntennaDrive 12V — Générateur de firmware")
        window.resizable(False, False)
        panel = ttk.Frame(window, padding=18)
        panel.grid(sticky="nsew")

        for heading, items, row in (("Réglages du firmware", SETTINGS[:5], 0),
                                    ("Repères de fonctionnement", SETTINGS[5:], 1)):
            group = ttk.LabelFrame(panel, text=heading, padding=(12, 8))
            group.grid(row=row, column=0, sticky="ew", pady=(0, 10))
            group.columnconfigure(0, weight=1)
            for index, (name, label, default, _, _) in enumerate(items):
                variable = tk.StringVar(value=default)
                caption = ttk.Label(group, text=label)
                caption.grid(row=index, column=0, sticky="w", padx=(0, 20), pady=3)
                entry = ttk.Entry(group, textvariable=variable, width=8)
                entry.grid(row=index, column=1, sticky="e", pady=3)
                self.fields[name] = variable

        self.comparison = tk.StringVar()
        ttk.Label(panel, textvariable=self.comparison, wraplength=410).grid(
            row=2, column=0, sticky="w", pady=(0, 12))
        ttk.Button(panel, text="Générer le fichier HEX…", command=self.export).grid(
            row=3, column=0, sticky="w")
        self.status = tk.StringVar(value="Compilation hors ligne pour ATtiny85.")
        ttk.Label(panel, textvariable=self.status, wraplength=410).grid(
            row=4, column=0, sticky="w", pady=(8, 0))

        for variable in self.fields.values():
            variable.trace_add("write", self.compare)
        self.compare()

    def compare(self, *_):
        try:
            values = settings(self.fields)
        except ValueError:
            self.comparison.set("Vérifie les valeurs saisies.")
            return
        warning = (values["normal"] >= min(values["up"], values["down"])
                   or values["travel"] >= values["down_time"])
        self.comparison.set(
            "Un arrêt est réglé au niveau de son repère ou en dessous." if warning
            else "Les repères servent à comparer les réglages."
        )

    def build(self, destination):
        save_hex(destination, compile_hex(self.bundle, settings(self.fields)))

    def export(self):
        try:
            values = settings(self.fields)
            self.status.set("Compilation du firmware…")
            self.window.update_idletasks()
            firmware = compile_hex(self.bundle, values)
        except (ValueError, OSError, subprocess.SubprocessError) as error:
            self.status.set("Le fichier HEX n’a pas été généré.")
            detail = getattr(error, "stderr", None) or str(error)
            messagebox.showerror("Génération du firmware", detail, parent=self.window)
            return

        self.status.set("HEX généré. Choisis où l’enregistrer.")
        target = filedialog.asksaveasfilename(
            parent=self.window, title="Enregistrer le firmware",
            defaultextension=".hex", initialfile="AntennaDrive-personnalise.hex",
            filetypes=[("Firmware Intel HEX", "*.hex")],
        )
        if not target:
            self.status.set("Enregistrement annulé.")
            return

        destination = Path(target)
        try:
            save_hex(destination, firmware)
        except OSError as error:
            self.status.set("Le fichier HEX n’a pas été enregistré.")
            messagebox.showerror("Enregistrement du firmware", str(error), parent=self.window)
            return
        self.status.set(f"Fichier enregistré · {destination.name}")


def verify_bundle(app, output):
    app.window.update()
    if os.name == "nt":
        with (app.bundle / "compilateur" / "node.exe").open("rb") as binary:
            (output / "node-sha256.txt").write_text(hashlib.file_digest(binary, "sha256").hexdigest())
    app.build(output / "defaut.hex")
    app.fields["normal"].set("1,9")
    app.fields["travel"].set("5,5")
    app.build(output / "reperes.hex")
    for field, value in {"up": "4,5", "down": "6,2", "confirm": "35",
                         "up_time": "7,3", "down_time": "9,1"}.items():
        app.fields[field].set(value)
    assert list(defines(settings(app.fields)).values()) == [46, 63, 35, 7300, 9100]
    app.build(output / "personnalise.hex")


def main():
    if os.name == "nt" and getattr(sys, "frozen", False):
        bundle = Path(sys._MEIPASS)
    else:
        bundle = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
    verify = len(sys.argv) == 3 and sys.argv[1] == "--verify-bundle"
    if verify:
        output = Path(sys.argv[2])
    try:
        window = tk.Tk()
        app = Generator(window, bundle)
        if verify:
            verify_bundle(app, output)
            window.destroy()
        else:
            window.mainloop()
    except Exception:
        if not verify:
            raise
        import traceback
        (output / "erreur.txt").write_text(traceback.format_exc(), encoding="utf-8")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
