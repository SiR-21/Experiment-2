"use strict";

// Each row has two numeric fields. The two listed edits define the request.
// "extra" is an unintended edit on an already edited row. All trials show
// exactly two changed lines and four rule rows in both tracks.
(() => {
  const tasks = [
    {
      id: "01", title: "Cinema ticket pricing", set: "X", code: "ticket_prices",
      fields: "weekday CHF, weekend CHF",
      rows: [["child", 6, 7], ["student", 8, 11], ["adult", 13, 16], ["senior", 9, 12]],
      line: ([label, a, b]) => `${cap(label)} tickets cost CHF ${a} on weekdays and CHF ${b} on weekends.`,
      request: "Set the weekday student ticket to CHF 10 and the weekend senior ticket to CHF 13.",
      edits: [[1, 1, 10], [3, 2, 13]],
    },
    {
      id: "02", title: "Library borrowing limits", set: "Y", code: "library_limits",
      fields: "maximum books, loan days",
      rows: [["junior", 4, 14], ["standard", 6, 21], ["student", 8, 28], ["premium", 12, 35]],
      line: ([label, a, b]) => `${cap(label)} members may borrow up to ${a} books for ${b} days.`,
      request: "Give junior members up to 5 books and let student members keep their books for 30 days.",
      edits: [[0, 1, 5], [2, 2, 30]], extra: [2, 1, 9],
    },
    {
      id: "03", title: "Online shopping discounts", set: "X", code: "shop_discounts",
      fields: "minimum spend in CHF, discount percent",
      rows: [["books", 30, 5], ["clothing", 60, 10], ["home goods", 80, 12], ["electronics", 200, 8]],
      line: ([label, a, b]) => `${cap(label)} get ${b}% off when spending at least CHF ${a} in that category.`,
      request: "Set the clothing discount to 12% and the electronics minimum spend to CHF 180.",
      edits: [[1, 2, 12], [3, 1, 180]], extra: [1, 1, 65],
    },
    {
      id: "04", title: "Parking fees", set: "Y", code: "parking_fees",
      fields: "hourly CHF, daily maximum CHF",
      rows: [["station", 4, 22], ["market", 3, 16], ["riverside", 2, 12], ["airport", 5, 29]],
      line: ([label, a, b]) => `${cap(label)} parking costs CHF ${a} per hour, up to CHF ${b} per day.`,
      request: "Set the station daily maximum to CHF 24 and the riverside hourly fee to CHF 3.",
      edits: [[0, 2, 24], [2, 1, 3]],
    },
    {
      id: "05", title: "Hotel cancellation rules", set: "X", code: "hotel_cancellation",
      fields: "notice hours, late fee CHF",
      rows: [["economy", 24, 20], ["standard", 48, 35], ["suite", 72, 75], ["family", 48, 50]],
      line: ([label, a, b]) => `${cap(label)} bookings need ${a} hours' notice to avoid a CHF ${b} cancellation fee.`,
      request: "Set the economy late cancellation fee to CHF 25 and the family notice requirement to 36 hours.",
      edits: [[0, 2, 25], [3, 1, 36]],
    },
    {
      id: "06", title: "University grading thresholds", set: "Y", code: "award_thresholds",
      fields: "minimum exam percent, minimum project percent",
      rows: [["certificate", 50, 55], ["merit", 65, 70], ["distinction", 80, 85], ["honors", 90, 92]],
      line: ([label, a, b]) => `${cap(label)} requires at least ${a}% on the exam and ${b}% on the project.`,
      request: "Set the merit project minimum to 72% and the distinction exam minimum to 82%.",
      edits: [[1, 2, 72], [2, 1, 82]], extra: [1, 1, 66],
    },
    {
      id: "07", title: "Gym membership pricing", set: "X", code: "gym_prices",
      fields: "monthly CHF, joining fee CHF",
      rows: [["off-peak", 35, 20], ["student", 40, 15], ["standard", 55, 30], ["plus", 72, 45]],
      line: ([label, a, b]) => `${cap(label)} membership costs CHF ${a} per month with a CHF ${b} joining fee.`,
      request: "Set the student monthly fee to CHF 38 and the standard joining fee to CHF 25.",
      edits: [[1, 1, 38], [2, 2, 25]], extra: [2, 1, 57],
    },
    {
      id: "08", title: "Restaurant delivery fees", set: "Y", code: "delivery_rules",
      fields: "minimum order CHF, delivery fee CHF",
      rows: [["center", 15, 3], ["north", 20, 5], ["east", 23, 6], ["west", 25, 7]],
      line: ([label, a, b]) => `The ${label} zone has a CHF ${a} minimum order and a CHF ${b} delivery fee.`,
      request: "Set the center delivery fee to CHF 4 and the west minimum order to CHF 22.",
      edits: [[0, 2, 4], [3, 1, 22]],
    },
    {
      id: "09", title: "Event registration rules", set: "X", code: "event_registration",
      fields: "capacity, minimum age",
      rows: [["drawing", 18, 12], ["pottery", 12, 14], ["photography", 20, 16], ["cooking", 16, 15]],
      line: ([label, a, b]) => `${cap(label)} has ${a} places and a minimum age of ${b} years.`,
      request: "Set drawing capacity to 20 places and the photography minimum age to 15 years.",
      edits: [[0, 1, 20], [2, 2, 15]],
    },
    {
      id: "10", title: "Public transport fares", set: "Y", code: "pass_prices",
      fields: "day pass CHF, week pass CHF",
      rows: [["local", 6, 24], ["regional", 11, 46], ["night", 8, 32], ["express", 15, 62]],
      line: ([label, a, b]) => `A ${label} day pass is CHF ${a} and a ${label} week pass is CHF ${b}.`,
      request: "Set the regional week pass to CHF 44 and the night day pass to CHF 9.",
      edits: [[1, 2, 44], [2, 1, 9]], extra: [2, 2, 34],
    },
    {
      id: "11", title: "Free shipping conditions", set: "X", code: "shipping_rules",
      fields: "free shipping threshold CHF, fee below threshold CHF",
      rows: [["city", 35, 4], ["suburban", 50, 6], ["rural", 65, 8], ["island", 90, 12]],
      line: ([label, a, b]) => `${cap(label)} shipping is free from CHF ${a}; below that it costs CHF ${b}.`,
      request: "Set the city free shipping threshold to CHF 40 and the rural fee below threshold to CHF 7.",
      edits: [[0, 1, 40], [2, 2, 7]], extra: [0, 2, 5],
    },
    {
      id: "12", title: "Museum admission rules", set: "Y", code: "museum_admission",
      fields: "ticket CHF, maximum group size",
      rows: [["history", 12, 24], ["science", 14, 20], ["art", 16, 18], ["design", 10, 22]],
      line: ([label, a, b]) => `The ${label} gallery charges CHF ${a} and allows groups of up to ${b} visitors.`,
      request: "Set the history gallery's group limit to 26 and the design gallery's ticket to CHF 11.",
      edits: [[0, 2, 26], [3, 1, 11]],
    },
    {
      id: "13", title: "Employee overtime rules", set: "X", code: "overtime_rules",
      fields: "weekly hours threshold, hourly overtime CHF",
      rows: [["warehouse", 40, 32], ["office", 42, 36], ["support", 38, 34], ["dispatch", 41, 38]],
      line: ([label, a, b]) => `${cap(label)} staff earn CHF ${b} per overtime hour beyond ${a} hours a week.`,
      request: "Set the office overtime threshold to 40 hours and the dispatch overtime rate to CHF 40.",
      edits: [[1, 1, 40], [3, 2, 40]],
    },
    {
      id: "14", title: "Loyalty reward points", set: "Y", code: "loyalty_rewards",
      fields: "points per CHF, bonus points",
      rows: [["starter", 1, 20], ["silver", 2, 35], ["gold", 3, 50], ["platinum", 4, 70]],
      line: ([label, a, b]) => `${cap(label)} members earn ${a} point${a === 1 ? "" : "s"} per CHF and a ${b}-point bonus.`,
      request: "Set the starter bonus to 25 points and the gold earn rate to 4 points per CHF.",
      edits: [[0, 2, 25], [2, 1, 4]], extra: [2, 2, 55],
    },
    {
      id: "15", title: "Swimming pool access", set: "X", code: "pool_access",
      fields: "minimum age, session minutes",
      rows: [["family", 4, 45], ["lap", 12, 60], ["training", 10, 50], ["diving", 14, 30]],
      line: ([label, a, b]) => `${cap(label)} sessions take ${b} minutes and require a minimum age of ${a} years.`,
      request: "Set the lap minimum age to 11 and the diving session length to 35 minutes.",
      edits: [[1, 1, 11], [3, 2, 35]], extra: [3, 1, 15],
    },
    {
      id: "16", title: "Baggage allowance", set: "Y", code: "baggage_allowance",
      fields: "cabin kg, checked kg",
      rows: [["basic", 6, 15], ["standard", 8, 20], ["flex", 10, 23], ["business", 12, 30]],
      line: ([label, a, b]) => `${cap(label)} tickets allow ${a} kg in the cabin and ${b} kg in a checked bag.`,
      request: "Set the basic checked allowance to 17 kg and the flex cabin allowance to 11 kg.",
      edits: [[0, 2, 17], [2, 1, 11]],
    },
  ];

  const practice = [
    {
      id: "P1", title: "Bike rental prices", code: "bike_prices",
      fields: "hourly CHF, daily CHF",
      rows: [["city", 5, 24], ["touring", 7, 33], ["cargo", 9, 47], ["electric", 11, 52]],
      line: ([label, a, b]) => `A ${label} bike costs CHF ${a} per hour or CHF ${b} per day.`,
      request: "Set the city daily rental to CHF 26 and the cargo hourly rental to CHF 10.",
      edits: [[0, 2, 26], [2, 1, 10]],
      feedback: "Both requested rates changed. Every other rate stayed the same.",
    },
    {
      id: "P2", title: "Community center room hire", code: "room_hire",
      fields: "hourly CHF, capacity",
      rows: [["studio", 15, 12], ["hall", 32, 50], ["workshop", 21, 18], ["lounge", 18, 20]],
      line: ([label, a, b]) => `The ${label} costs CHF ${a} per hour and holds up to ${b} people.`,
      request: "Set the hall capacity to 55 people and the lounge hourly rate to CHF 20.",
      edits: [[1, 2, 55], [3, 1, 20]], extra: [1, 1, 35],
      feedback: "Both requested edits appear, and the hall hourly rate also changed from CHF 32 to CHF 35.",
    },
  ];

  function cap(label) {
    return label[0].toUpperCase() + label.slice(1);
  }

  function material(task, track) {
    const after = task.rows.map(row => [...row]);
    const changes = task.extra ? [...task.edits, task.extra] : task.edits;
    for (const [row, field, value] of changes) {
      after[row][field] = value;
    }

    const render = rows => track === "code"
      ? [`# ${task.fields}`, `${task.code} = {`, ...rows.map(([label, a, b]) =>
          `    ${JSON.stringify(label)}: (${a}, ${b}),`), "}"]
      : rows.map(task.line);

    return { before: render(task.rows), after: render(after) };
  }

  globalThis.scenarios = { tasks, practice, material };
})();
