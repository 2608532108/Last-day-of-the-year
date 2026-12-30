package io.github.u2608532108.smoothdial;



/** Main thread only. A stale callback cannot finish or overwrite a later request. */
final class ModePump {
    interface Reply { void complete(boolean ok); }
    interface Sender { void send(int id, int mode, Reply reply); }
    enum Result { SENT, FAILED, SUPERSEDED }
    interface Finish { void end(Result result); }
    private static final class Job {
        final int id, mode;
        final Finish done;
        Job(int id,int mode,Finish done){this.id=id;this.mode=mode;this.done=done;}
    }
    private final Sender sender;
    private Job queued;
    private Job running;
    ModePump(Sender sender){this.sender=sender;}
    static int next(int previous){return (previous+1)%3;}
    void submit(int id,int mode,Finish done){
        // Every tap advances the mode before enqueueing. When Wear is late
        // skip intermediate destinations instead of replaying a long backlog.
        Job old=queued;
        queued=new Job(id,mode,done);
        if(old!=null)old.done.end(Result.SUPERSEDED);
        drain();
    }
    private void drain(){
        if(running!=null || queued==null)return;
        final Job task=queued;
        queued=null;
        running=task;
        Reply reply=ok->{
            if (running!=task)return;
            try { task.done.end(ok ? Result.SENT : Result.FAILED); }
            finally { running=null;drain(); }
        };
        try { sender.send(task.id,task.mode,reply); }
        catch(RuntimeException | LinkageError e) {reply.complete(false);}
    }
}
