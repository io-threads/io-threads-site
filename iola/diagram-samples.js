// Diagram pieces and their samples. Each sample names the slide area (job) it serves, so the coverage map can count it.
// All sample data is made up.
window.IOLA_DIAGRAMS = [
  { type: "cycle", n: "Cycle", s: "Steps that come back around.", states: [
    { area: "Show something that repeats", data: { title: "Our monthly close", center: "Every month", items: [{ t: "Collect invoices" }, { t: "Match payments" }, { t: "Review costs" }, { t: "Report to leads" }, { t: "Set next budget" }, { t: "Fix what slipped" }] } },
    { area: "Follow a product from first idea to end of life", data: { title: "A product’s life", items: [{ t: "Idea" }, { t: "Build" }, { t: "Launch" }, { t: "Grow" }, { t: "Mature" }, { t: "Retire" }] } },
    { area: "Walk through how software gets built", data: { title: "How a feature ships", items: [{ t: "Plan" }, { t: "Design" }, { t: "Build" }, { t: "Test" }, { t: "Release" }, { t: "Learn" }] } },
    { area: "Give a coaching session a clear structure", data: { title: "A coaching hour", center: "The person", items: [{ t: "Goal for today" }, { t: "What’s true now" }, { t: "Options" }, { t: "Next step" }] } },
    { area: "Show who plays which role on a team", data: { title: "Who does what on a launch", center: "Launch lead", items: [{ t: "Product" }, { t: "Design" }, { t: "Engineering" }, { t: "Marketing" }, { t: "Sales" }, { t: "Support" }, { t: "Finance" }] } }] },
  { type: "steps", n: "Steps", s: "A climb from where you are to the goal.", states: [
    { area: "Show a climb from start to goal", data: { title: "From pilot to every store", items: [{ t: "1 store", n: "Prove it works" }, { t: "5 stores", n: "Train the managers" }, { t: "1 region", n: "Fix the supply" }, { t: "3 regions", n: "Hire a lead per region" }, { t: "Every store", n: "Run it as normal" }] } },
    { area: "Help people move from the old way to the new one", data: { title: "Moving the team to the new system", items: [{ t: "Say why", n: "1 page, 1 meeting" }, { t: "Pick champions", n: "1 per team" }, { t: "Train", n: "Short sessions" }, { t: "Switch", n: "Old system locked" }, { t: "Check in", n: "After 30 days" }] } }] },
  { type: "pyramid", n: "Pyramid", s: "Layers that rank from the base to the peak.", states: [
    { area: "Rank things from base to peak", data: { title: "What customers need from us", items: [{ t: "Delight", n: "Little extras they remember" }, { t: "Ease", n: "Quick to order, quick to fix" }, { t: "Reliability", n: "It arrives when we said" }, { t: "Safety", n: "It works and it’s safe" }] } },
    { area: "Decide what a brand stands for and how to grow it", data: { title: "What the brand stands for", items: [{ t: "Purpose", n: "Good food, no waste" }, { t: "Promise", n: "Fresh the day you order" }, { t: "Personality", n: "Warm, plain-spoken" }, { t: "Proof", n: "Local farms, open kitchen" }] } }] },
  { type: "venn", n: "Venn", s: "Where two or three things overlap.", states: [
    { area: "Show where things overlap", data: { title: "Where we should play", center: "Our sweet spot", items: [{ t: "What buyers want" }, { t: "What we do well" }, { t: "What rivals skip" }] } },
    { area: "Work out who has influence and how to handle them", data: { title: "Who matters most to the move", center: "Keep close", items: [{ t: "High influence" }, { t: "High interest" }] } }] },
  { type: "fishbone", n: "Fishbone", s: "The causes that led to one problem.", states: [
    { area: "Find out why a problem happened", data: { title: "Why orders shipped late in March", head: "Late orders", items: [{ t: "People", n: "2 pickers out sick" }, { t: "Process", n: "No rush-order rule" }, { t: "Suppliers", n: "Boxes came a week late" }, { t: "Systems", n: "Stock count was wrong" }, { t: "Demand", n: "Spring sale doubled orders" }, { t: "Place", n: "Loading dock repairs" }] } }] },
  { type: "timeline", n: "Timeline", s: "Events in order, with their dates.", states: [
    { area: "Put events in order", data: { title: "How the company grew", items: [{ n: "2019", t: "Shop opens" }, { n: "2021", t: "Online orders start" }, { n: "2023", t: "Second city" }, { n: "2025", t: "Own kitchen" }, { n: "2026", t: "Wholesale" }] } },
    { area: "Get a new product out the door", data: { title: "Launch plan", items: [{ n: "Week 1", t: "Price agreed" }, { n: "Week 2", t: "Team briefed" }, { n: "Week 4", t: "Stock in" }, { n: "Week 5", t: "Press preview" }, { n: "Week 6", t: "Launch day" }] } }] },
  { type: "roadmap", n: "Roadmap", s: "What’s coming, and when, as a road.", states: [
    { area: "Show what is coming and when", data: { title: "This year’s roadmap", items: [{ n: "Q1", t: "New menu" }, { n: "Q2", t: "Delivery app" }, { n: "Q3", t: "Third city" }, { n: "Q4", t: "Gift boxes" }, { n: "Next year", t: "Franchise pilot" }] } },
    { area: "Convince investors to fund you", data: { title: "What the money pays for", items: [{ n: "Month 1", t: "Hire a head chef" }, { n: "Month 3", t: "Second kitchen" }, { n: "Month 6", t: "Break even" }, { n: "Month 12", t: "2 new cities" }] } }] },
  { type: "puzzle", n: "Puzzle", s: "Separate pieces that make one whole.", states: [
    { area: "Show separate pieces making one whole", data: { title: "What makes a good delivery", items: [{ t: "Fresh food" }, { t: "Good packaging" }, { t: "On-time driver" }, { t: "Clear tracking" }, { t: "Easy returns" }, { t: "A thank-you note" }, { t: "Fair price" }, { t: "Kind support" }] } }] },
  { type: "hexagon", n: "Hexagon", s: "Equal parts, packed close.", states: [
    { area: "Judge how tough an industry is to compete in", data: { title: "What makes catering hard to enter", items: [{ t: "Buyer power" }, { t: "Supplier power" }, { t: "New rivals" }, { t: "Substitutes" }, { t: "Existing rivals" }] } },
    { area: "Explain why the company exists and where it is headed", data: { title: "What we believe", items: [{ t: "Food should be fresh" }, { t: "Waste is a cost" }, { t: "Staff stay when trusted" }, { t: "Local beats far" }] } }] },
  { type: "flow", n: "Flow", s: "A process from one step to the next.", states: [
    { area: "Follow a buyer from first contact to loyalty", data: { title: "A buyer’s path", items: [{ t: "Hears of us", n: "A friend’s party" }, { t: "Looks us up", n: "Menu and reviews" }, { t: "Trial order", n: "Small and cheap" }, { t: "Second order", n: "Bigger event" }, { t: "Tells friends", n: "Referral code" }] } },
    { area: "Trace goods from source to buyer", data: { title: "From farm to table", items: [{ t: "Farm" }, { t: "Market" }, { t: "Our kitchen" }, { t: "Cold van" }, { t: "Event" }, { t: "Guests" }, { t: "Compost" }] } },
    { area: "Decide who does what when things go wrong", data: { title: "When an order fails", items: [{ t: "Spot it", n: "Support" }, { t: "Tell the lead", n: "Within 10 minutes" }, { t: "Call the customer", n: "The lead" }, { t: "Fix or refund", n: "Operations" }] } },
    { area: "Show what is in the deck", data: { title: "What’s in this deck", items: [{ t: "Where we are" }, { t: "What we learned" }, { t: "The plan" }, { t: "What it costs" }, { t: "Your decision" }] } }] },
  { type: "matrix", n: "Matrix", s: "A grid of quadrants or cells.", states: [
    { area: "Size up what helps you and what could hurt you", data: { title: "Where we stand", items: [{ t: "Strengths", n: "Loyal customers, fast kitchen" }, { t: "Weaknesses", n: "One supplier for boxes" }, { t: "Opportunities", n: "Office lunches are growing" }, { t: "Threats", n: "Food costs rising" }] } },
    { area: "Keep work, people and deadlines on track", data: { title: "What to do next", items: [{ t: "Do now", n: "Urgent and important" }, { t: "Plan", n: "Important, not urgent" }, { t: "Hand off", n: "Urgent, less important" }, { t: "Drop", n: "Neither" }] } }] },
  { type: "compare", n: "Compare", s: "Two options, side by side.", left: true, states: [
    { area: "See how you stack up against rivals", data: { title: "Us and the nearest rival", left: "Us", right: "Nearest rival", items: [{ t: "Price", a: "Mid-range", b: "Lower" }, { t: "Delivery", a: "Same day", b: "Next day" }, { t: "Menu", a: "Changes weekly", b: "Fixed" }, { t: "Reviews", a: "4.7 stars", b: "4.2 stars" }] } }] },
  { type: "tree", n: "Tree", s: "A lead and the groups under it.", states: [
    { area: "Turn goals into numbers you can check", data: { title: "This quarter’s goal", head: "Grow office lunches", items: [{ t: "More offices", kids: ["20 new offices", "2 sales events"] }, { t: "Bigger orders", kids: ["Average up 15%", "New party menu"] }, { t: "Keep them", kids: ["9 in 10 reorder", "Reply within an hour"] }] } },
    { area: "Break an audience into groups worth targeting", data: { title: "Who we sell to", head: "All buyers", items: [{ t: "Offices", kids: ["Weekly lunches", "Big budgets"] }, { t: "Families", kids: ["Birthdays", "Price matters"] }, { t: "Venues", kids: ["Weddings", "Plan months ahead"] }] } }] },
  { type: "cards", n: "Cards", s: "A few items, each with a short note.", states: [
    { area: "Say who you are and who is on the team", data: { title: "The team", items: [{ t: "Ana", n: "Head chef, 15 years in kitchens" }, { t: "Ben", n: "Operations, runs the vans" }, { t: "Chi", n: "Sales, knows every office" }, { t: "Dee", n: "Finance, keeps us honest" }] } },
    { area: "Tell people what the meeting will cover", data: { title: "Today’s meeting", items: [{ t: "Last month", n: "What happened" }, { t: "The numbers", n: "Sales and costs" }, { t: "The launch", n: "Where we are" }, { t: "Decisions", n: "What we need from you" }] } }] },
  { type: "donut", n: "Donut", s: "One whole, split into parts.", states: [
    { area: "Show where the money comes from", data: { title: "Where the money comes from", unit: "%", center: "Revenue", items: [{ t: "Office lunches", v: 45 }, { t: "Events", v: 30 }, { t: "Gift boxes", v: 15 }, { t: "Classes", v: 10 }] } },
    { area: "Work out how much a buyer is worth long term", data: { title: "What an office buyer brings over 3 years", unit: "%", center: "Lifetime", items: [{ t: "Year 1", v: 40 }, { t: "Year 2", v: 35 }, { t: "Year 3", v: 25 }] } }] },
  { type: "board", n: "Board", s: "Columns of work, with the cards in each.", states: [
    { area: "Keep work, people and deadlines on track", data: { title: "Launch board", items: [{ t: "To do", kids: ["Print menus", "Book the photographer"] }, { t: "Doing", kids: ["Price the gift box", "Train new staff"] }, { t: "Done", kids: ["Pick the date", "Order boxes"] }] } }] }
];
// each shape becomes one piece in the library; its samples are its states
window.IOLA_DIAGRAM_PIECES = () => window.IOLA_DIAGRAMS.map(D => ({
  id: "diagram-" + D.type, n: D.n, g: "Diagrams", s: D.s, live: true,
  states: D.states.map(st => ({ name: st.area, area: st.area, data: st.data })),
  use: ["Pick it for the job the slide has to do. The states above each serve one slide area.", "Keep each label to a few words. Put the detail in the note."],
  no: ["Don’t fill every part for the sake of it. Fewer parts read faster.", "Don’t use color alone to carry meaning. Each part has a label."],
  d: [["title", "text", "No", "State the point of the slide"], ["items", "list", "Yes", "One entry per part, in order"], ["items[].t", "text", "Yes", "The label"], ["items[].n", "text", "No", "A short note, a date or an owner"], ["note", "text", "No", "Where the content comes from"]],
  a: [["type", "attribute", D.type], ["--io-plate-1 to 6", "CSS variables", "The part colors. The Color page writes these for you"]],
  x: "The diagram is an image with a spoken description built from its title and labels. Set “alt” to write your own.",
  r: ["key-layouts", "chart-flag"]
}));
window.PIECES.push(...window.IOLA_DIAGRAM_PIECES());
