// Replace these mock promises with real HTTP clients when backend endpoints are ready.
export const culinaryApi = {
  parseVideo: async (fileName: string) => ({ taskId: 'PARSE_20260917_01', fileName, status: 'completed' }),
  generateProcess: async () => ({ processId: 'RecipeProcess_V1.2', status: 'completed' }),
  generateMachineTask: async () => ({ taskId: 'RobotTask_092', instructionCount: 38, status: 'ready' }),
  dispatchTask: async () => ({ taskId: 'RobotTask_092', status: 'queued' }),
  ask: async (question: string) => ({ question, answerId: 'QA_092', grounded: true })
};
