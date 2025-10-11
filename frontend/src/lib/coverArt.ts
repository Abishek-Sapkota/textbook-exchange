import type { Book } from "../api/types";

// Line drawings on a 100 x 100 grid. The first match wins, so put narrower subjects first.
const DRAWINGS: [RegExp, string][] = [
  // Cylinder
  [/database|dbms/i, "M15 25a35 12 0 1 0 70 0a35 12 0 1 0-70 0V75a35 12 0 0 0 70 0V25M15 50a35 12 0 0 0 70 0"],
  // Tree
  [
    /data structure|algorithm/i,
    "M42 8H58V24H42ZM18 42H34V58H18ZM66 42H82V58H66ZM4 76H20V92H4ZM32 76H48V92H32ZM46 24L30 42M54 24L70 42M23 58L14 76M29 58L38 76",
  ],
  // Bar chart
  [/statistic|probability/i, "M8 90H92M16 90V62H30V90M36 90V40H50V90M56 90V16H70V90M76 90V52H90V90"],
  // T-account
  [/account|financ|econom|audit/i, "M10 20H90M50 20V90M18 38H42M18 52H42M18 66H34M58 38H82M58 52H74"],
  // Cube
  [/drawing|graphics|design/i, "M50 10L88 30V70L50 90L12 70V30ZM12 30L50 50L88 30M50 50V90"],
  // Curly braces
  [/programming|software|java|python/i, "M38 12C22 12 30 46 14 50C30 54 22 88 38 88M62 12C78 12 70 46 86 50C70 54 78 88 62 88"],
  // Chip
  [
    /computer|electronic|digital|microprocessor/i,
    "M28 28H72V72H28ZM40 28V12M60 28V12M40 88V72M60 88V72M28 40H12M28 60H12M88 40H72M88 60H72",
  ],
  // Rings
  [
    /physic|chemi/i,
    "M40 50a10 10 0 1 0 20 0a10 10 0 1 0-20 0M25 50a25 25 0 1 0 50 0a25 25 0 1 0-50 0M10 50a40 40 0 1 0 80 0a40 40 0 1 0-80 0",
  ],
  // Sine wave on axes
  [/math|calculus|algebra/i, "M5 50C20 5 35 5 50 50S80 95 95 50M5 50H95M50 5V95"],
  // Organisation chart
  [/management|business|marketing/i, "M38 10H62V28H38ZM50 28V50M20 68V50H80V68M8 68H32V86H8ZM68 68H92V86H68Z"],
];

const OPEN_BOOK = "M50 24C38 14 22 14 8 18V80C22 76 38 76 50 86C62 76 78 76 92 80V18C78 14 62 14 50 24ZM50 24V86";

const drawingFor = (text: string) => DRAWINGS.find(([subject]) => subject.test(text))?.[1];

/** The title decides. Courses are only a hint, since one book can serve several. */
export const coverArt = (book: Book) =>
  drawingFor(book.title) ?? drawingFor(book.courses.map((course) => course.name).join(" ")) ?? OPEN_BOOK;

/** Looks random, but a book keeps its colour on every page. The multiplier just scatters nearby ids. */
export const coverColour = (book: Book) => (Math.imul(book.id, 2654436777) >>> 16) % 5;
