"""Input adapters. Each one only calls engine.submit(kind, source) -- the engine decides what happens."""
import threading

KEYS = {"e": "encounter", "l": "loot", "b": "bless", "r": "recruit", "k": "smite", "t": "twist",
        "+": "difficulty_up", "-": "difficulty_down", "n": "night", "d": "day", "m": "motion", "s": "speed",
        "v": "view", "w": "storm"}


def start_keyboard(engine, stop):
    def loop():
        print("Keys (then Enter): " + "  ".join(f"{k}={v}" for k, v in KEYS.items()), flush=True)
        while not stop.is_set():
            try:
                line = input().strip()
            except EOFError:
                return
            for ch in line:
                if ch in KEYS:
                    engine.submit(KEYS[ch], "keyboard")
    threading.Thread(target=loop, daemon=True).start()


def start_gpio(engine, cfg):
    """Untested until P4 (needs the Pi + breadboard). Requires `sudo apt install python3-gpiozero`."""
    from gpiozero import LED, Button, DigitalInputDevice, MotionSensor

    held = []
    for pin, kind in cfg["buttons"].items():
        b = Button(int(pin), bounce_time=0.05)
        b.when_pressed = lambda kind=kind: engine.submit(kind, "gpio")
        held.append(b)
    if cfg.get("motion_sensor"):
        pir = MotionSensor(cfg["motion_sensor"])
        pir.when_motion = lambda: engine.submit("motion", "sensor")
        held.append(pir)
    if cfg.get("light_sensor"):
        light = DigitalInputDevice(cfg["light_sensor"])
        light.when_activated = lambda: engine.submit("night", "sensor")
        light.when_deactivated = lambda: engine.submit("day", "sensor")
        held.append(light)
    ok, down = LED(cfg["led_ok"]), LED(cfg["led_down"])

    def leds():
        import time
        while True:
            party = engine.public.get("party", [])
            anyone_down = any(h["condition"] in ("down", "dead") for h in party)
            death = engine.public.get("highlights") and engine.public["highlights"][-1]["kind"] == "death" \
                and engine.public["tick"] - engine.public["highlights"][-1]["tick"] < 5
            ok.value = bool(party) and not anyone_down
            if death:
                down.blink(0.15, 0.15, n=6, background=False)
            else:
                down.value = anyone_down
            time.sleep(0.5)
    threading.Thread(target=leds, daemon=True).start()
    engine.gpio_refs = held
