import { renderMarkdown } from '../utils/markdown';

export default function MarkdownRenderer({ content }) {
  return renderMarkdown(content);
}
