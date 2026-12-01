export const PASSPHRASE = '.tie5roanl'
export const FEATURE_COUNT = 31

export type KeystrokeEvent = {
  type: 'keydown' | 'keyup'
  key: string
  timestamp: number
}

function roundToFour(value: number) {
  return Number(value.toFixed(4))
}

// This extracts the 31 features required by the Scaled Manhattan backend.
export function extract31Features(events: any[]): number[] {
  const EXPECTED_KEYS = ['.', 't', 'i', 'e', '5', 'r', 'o', 'a', 'n', 'l', 'Enter'];

  const downTimes: number[] = []
  const releaseTimes: number[] = []
  const pressedKeys: string[] = []
  const active = new Map<string, number>()

  for (const event of events) {
    if (!event || (event.type !== 'keydown' && event.type !== 'keyup')) continue

    let key = event.key;

    // Ignore modifiers entirely
    if (['Shift', 'Control', 'Alt', 'Meta', 'CapsLock', 'Tab'].includes(key)) continue;
    if (key.length === 1) key = key.toLowerCase();

    if (event.type === 'keydown') {
      // Ignore auto-repeat
      if (active.has(key)) continue;

      const expected = EXPECTED_KEYS[pressedKeys.length]
      if (key !== expected) {
        throw new Error(`Expected ${expected}, got ${key}`)
      }

      active.set(key, event.timestamp)
      pressedKeys.push(key)
      downTimes.push(event.timestamp)
      continue
    }

    if (event.type === 'keyup') {
      // Only process keyup if we actually pressed it
      if (active.has(key)) {
        active.delete(key);
        // CRITICAL FIX: Push to releaseTimes based on the order of keys pressed!
        releaseTimes.push(event.timestamp);
      }
    }
  }

  // If we have 11 downs and 11 releases, we are good
  if (pressedKeys.length !== 11 || releaseTimes.length !== 11) {
    console.error("Error: Expected 11 keys, got", { pressed: pressedKeys.length, released: releaseTimes.length });
    throw new Error('A complete phrase and Enter press are required to extract features.')
  }

  const roundToFour = (num: number) => Math.round(num * 10000) / 10000;

  const holdTimes = downTimes.map((downAt, index) => roundToFour((releaseTimes[index] - downAt) / 1000))
  const downDownTimes = downTimes.slice(1).map((downAt, index) => roundToFour((downAt - downTimes[index]) / 1000))
  const upDownTimes = downTimes.slice(1).map((downAt, index) => roundToFour((downAt - releaseTimes[index]) / 1000))

  return [...holdTimes, ...downDownTimes, ...upDownTimes]
}