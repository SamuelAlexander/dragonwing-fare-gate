"""MQTT in and out. Ticket taps come in, events and hourly counts go out. No picture and no person ever leaves the board.

    in   faregate/tap      {"lane": "lane1"}              one message for each accepted ticket
    out  faregate/event    {"event": "mismatch", "lane": "lane2", "tickets": 1, "people": 2, "text": "1 ticket, 2 people", ...}
    out  faregate/counts   [{"hour": 0, "lane": "lane1", "tickets": 12, "people": 13, ...}]        retained

A tap counts at the moment it arrives on the app's own clock, so the gate's clock never has to match ours.
"""
import json, queue


class Bus:
    def __init__(self, host="127.0.0.1", port=1883, root="faregate", client=None):
        if client is None:
            import paho.mqtt.client as mqtt
            client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
            client.on_connect = lambda c, *_: c.subscribe(f"{root}/tap", qos=1)      # also after a reconnect
            client.on_message = lambda c, u, m: self.got(m.payload)
            client.connect(host, port); client.loop_start()
        self.c, self.root, self.q, self.bad = client, root, queue.Queue(), 0

    def got(self, payload):
        try: self.q.put(str(json.loads(payload)["lane"]))
        except (ValueError, KeyError, TypeError): self.bad += 1       # a broken message must not stop the app

    def taps(self):
        """Lanes tapped since the last call."""
        out = []
        while True:
            try: out.append(self.q.get_nowait())
            except queue.Empty: return out

    def event(self, e): self.c.publish(f"{self.root}/event", json.dumps(e), qos=1)
    def counts(self, table): self.c.publish(f"{self.root}/counts", json.dumps(table), qos=1, retain=True)
    def close(self): self.c.loop_stop(); self.c.disconnect()
