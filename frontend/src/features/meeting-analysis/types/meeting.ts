export type Task = { description: string; assignees: string[]; deadline: string | null };
export type MeetingResult = { summary: string; tasks: Task[] };
