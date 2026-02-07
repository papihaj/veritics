import { useState } from "react";
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { MessageSquare, Reply, Trash2, Send, Loader2 } from "lucide-react";
import { useComments, useCreateComment, useDeleteComment } from "@/hooks/useProjects";
import { useAuth } from "@/context/AuthContext";
import type { Comment } from "@/lib/api";

interface CommentPanelProps {
  projectId: number;
  category: string;
  fileId?: number;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

function timeAgo(dateStr: string): string {
  const date = new Date(dateStr);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffMin = Math.floor(diffMs / 60000);
  if (diffMin < 1) return "just now";
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return `${diffHr}h ago`;
  const diffDays = Math.floor(diffHr / 24);
  return `${diffDays}d ago`;
}

function getInitials(email: string): string {
  const parts = email.split("@")[0].split(/[._-]/);
  if (parts.length >= 2) {
    return (parts[0][0] + parts[1][0]).toUpperCase();
  }
  return email.substring(0, 2).toUpperCase();
}

function CommentItem({
  comment,
  currentUserEmail,
  onReply,
  onDelete,
  isDeleting,
  isReply,
}: {
  comment: Comment;
  currentUserEmail: string;
  onReply: (commentId: number) => void;
  onDelete: (commentId: number) => void;
  isDeleting: boolean;
  isReply?: boolean;
}) {
  const isOwn = comment.user_email === currentUserEmail;

  return (
    <div className={`${isReply ? "ml-8 border-l-2 border-gray-100 pl-4" : ""}`}>
      <div className="flex items-start gap-3 py-3">
        <span className="inline-flex items-center justify-center w-8 h-8 rounded-full bg-blue-100 text-blue-700 text-xs font-medium flex-shrink-0">
          {getInitials(comment.user_email)}
        </span>
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1">
            <span className="text-sm font-medium text-gray-900 truncate">
              {comment.user_email}
            </span>
            <span className="text-xs text-gray-400">
              {timeAgo(comment.created_at)}
            </span>
          </div>
          <p className="text-sm text-gray-700 whitespace-pre-wrap">{comment.content}</p>
          <div className="flex items-center gap-2 mt-2">
            {!isReply && (
              <button
                onClick={() => onReply(comment.id)}
                className="inline-flex items-center gap-1 text-xs text-gray-400 hover:text-gray-600 transition-colors"
              >
                <Reply className="w-3 h-3" />
                Reply
              </button>
            )}
            {isOwn && (
              <button
                onClick={() => onDelete(comment.id)}
                disabled={isDeleting}
                className="inline-flex items-center gap-1 text-xs text-gray-400 hover:text-red-500 transition-colors"
              >
                <Trash2 className="w-3 h-3" />
                Delete
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Replies */}
      {comment.replies && comment.replies.length > 0 && (
        <div className="space-y-0">
          {comment.replies.map((reply) => (
            <CommentItem
              key={reply.id}
              comment={reply}
              currentUserEmail={currentUserEmail}
              onReply={onReply}
              onDelete={onDelete}
              isDeleting={isDeleting}
              isReply
            />
          ))}
        </div>
      )}
    </div>
  );
}

export function CommentPanel({ projectId, category, fileId, open, onOpenChange }: CommentPanelProps) {
  const { user } = useAuth();
  const { comments, isLoading } = useComments(open ? projectId : null, category, fileId);
  const { createComment, isCreating } = useCreateComment(projectId);
  const { deleteComment, isDeleting } = useDeleteComment(projectId);

  const [newComment, setNewComment] = useState("");
  const [replyingTo, setReplyingTo] = useState<number | null>(null);
  const [replyContent, setReplyContent] = useState("");

  const handleSubmit = async () => {
    const content = newComment.trim();
    if (!content) return;

    await createComment({ content, category, file_id: fileId });
    setNewComment("");
  };

  const handleReply = async () => {
    const content = replyContent.trim();
    if (!content || !replyingTo) return;

    await createComment({ content, category, file_id: fileId, parent_id: replyingTo });
    setReplyContent("");
    setReplyingTo(null);
  };

  const handleDelete = async (commentId: number) => {
    await deleteComment(commentId);
  };

  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent className="w-[420px] sm:w-[480px] flex flex-col">
        <SheetHeader className="pb-4 border-b">
          <SheetTitle className="flex items-center gap-2">
            <MessageSquare className="w-5 h-5 text-blue-600" />
            {category} Comments
          </SheetTitle>
        </SheetHeader>

        {/* Comment List */}
        <div className="flex-1 overflow-y-auto py-4 space-y-1">
          {isLoading ? (
            <div className="flex items-center justify-center py-8">
              <Loader2 className="w-5 h-5 animate-spin text-gray-400" />
            </div>
          ) : comments.length === 0 ? (
            <div className="text-center py-12">
              <MessageSquare className="w-10 h-10 text-gray-200 mx-auto mb-3" />
              <p className="text-sm text-gray-500">No comments yet</p>
              <p className="text-xs text-gray-400 mt-1">Be the first to add a comment</p>
            </div>
          ) : (
            <div className="divide-y divide-gray-100">
              {comments.map((comment) => (
                <div key={comment.id}>
                  <CommentItem
                    comment={comment}
                    currentUserEmail={user?.email || ""}
                    onReply={(id) => {
                      setReplyingTo(replyingTo === id ? null : id);
                      setReplyContent("");
                    }}
                    onDelete={handleDelete}
                    isDeleting={isDeleting}
                  />

                  {/* Inline reply form */}
                  {replyingTo === comment.id && (
                    <div className="ml-11 mb-3 flex gap-2">
                      <Textarea
                        value={replyContent}
                        onChange={(e) => setReplyContent(e.target.value)}
                        placeholder="Write a reply..."
                        className="min-h-[60px] text-sm resize-none"
                        onKeyDown={(e) => {
                          if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
                            handleReply();
                          }
                        }}
                      />
                      <Button
                        size="sm"
                        onClick={handleReply}
                        disabled={isCreating || !replyContent.trim()}
                        className="self-end"
                      >
                        {isCreating ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
                      </Button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* New Comment Input */}
        <div className="border-t pt-4 space-y-2">
          <Textarea
            value={newComment}
            onChange={(e) => setNewComment(e.target.value)}
            placeholder="Add a comment..."
            className="min-h-[80px] resize-none"
            onKeyDown={(e) => {
              if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
                handleSubmit();
              }
            }}
          />
          <div className="flex items-center justify-between">
            <span className="text-xs text-gray-400">Cmd+Enter to send</span>
            <Button
              onClick={handleSubmit}
              disabled={isCreating || !newComment.trim()}
              size="sm"
              className="gap-1"
            >
              {isCreating ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
              Send
            </Button>
          </div>
        </div>
      </SheetContent>
    </Sheet>
  );
}
