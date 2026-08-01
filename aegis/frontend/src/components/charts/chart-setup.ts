import {
  Chart as ChartJS,
  ArcElement,
  RadialLinearScale,
  PointElement,
  LineElement,
  Filler,
  Tooltip,
  Legend,
  CategoryScale,
  LinearScale,
  BarElement,
} from "chart.js";

// Registered once, imported (for the side effect) by every chart component.
ChartJS.register(
  ArcElement,
  RadialLinearScale,
  PointElement,
  LineElement,
  Filler,
  Tooltip,
  Legend,
  CategoryScale,
  LinearScale,
  BarElement,
);

export const CHART_FONT = {
  family: "Inter, sans-serif",
  size: 11,
};

export const CHART_PALETTE = [
  "#3E7BFA",
  "#9B5CFF",
  "#33E6C9",
  "#FFB13C",
  "#FF4468",
  "#6FA0FF",
  "#B98CFF",
  "#22D3EE",
  "#F59E0B",
  "#FB7185",
  "#818CF8",
  "#34D399",
  "#94A3B8",
];
