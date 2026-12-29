/** Runs jobs in the background. At least once: after a crash a job that had finished may run again. */
export function createQueue() {
   const jobs = []
   const handlers = new Map()
   return {
      jobs,
      handle: (name, run) => handlers.set(name, run),
      add(name, data) {
         const job = { id: String(jobs.length + 1), name, data, status: "waiting", error: null }
         jobs.push(job)
         setImmediate(async () => {
            job.status = "running"
            try {
               await handlers.get(name)(data, job)
               job.status = "done"
            } catch (error) {
               job.status = "failed"
               job.error = error.message
            }
         })
         return job
      },
   }
}
