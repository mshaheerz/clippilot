/* The left rail: one module per tool. */
import { MediaTool } from "./media.js";
import { AiTool } from "./ai.js";
import { TextTool } from "./text.js";
import { SubsTool } from "./subs.js";
import { ElementsTool } from "./elements.js";
import { AudioTool } from "./audio.js";
import { ThumbTool } from "./thumb.js";
import { TagsTool } from "./tags.js";
import { PublishTool } from "./publish.js";

export const TOOLS = [
  { key: "media", label: "Media", icon: "media", C: MediaTool },
  { key: "ai", label: "AI tools", icon: "ai", C: AiTool },
  { key: "text", label: "Text", icon: "text", C: TextTool },
  { key: "subs", label: "Subtitles", icon: "subs", C: SubsTool },
  { key: "elements", label: "Elements", icon: "elements", C: ElementsTool },
  { key: "audio", label: "Audio", icon: "audio", C: AudioTool },
  { key: "thumb", label: "Thumbnail", icon: "thumb", title: "AI thumbnail", C: ThumbTool },
  { key: "tags", label: "Hashtags", icon: "tags", title: "Title and hashtags", C: TagsTool },
  { key: "publish", label: "Publish", icon: "publish", C: PublishTool },
];
