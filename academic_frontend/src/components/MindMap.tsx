import { Sparkles, Loader2 } from 'lucide-react';
import { Button } from './Button';

interface MindMapNode {
  name: string;
  children?: MindMapNode[];
}

interface MindMapData {
  name?: string;
  central_topic?: string;
  children?: MindMapNode[];
  branches?: MindMapNode[];
}

interface MindMapProps {
  data: MindMapData;
  onRegenerate?: () => void;
  loading?: boolean;
}

export function MindMap({ data, onRegenerate, loading }: MindMapProps) {
  const root: MindMapNode = {
    name: data.name || data.central_topic || 'الموضوع الرئيسي',
    children: data.children || data.branches || [],
  };

  const renderNode = (node: MindMapNode, depth: number = 0) => {
    const hasChildren = node.children && node.children.length > 0;
    
    return (
      <div className={`flex flex-col items-center gap-2 ${depth > 0 ? 'mt-2' : ''}`}>
        <div
          className={`px-4 py-2 rounded-lg border-2 text-center ${
            depth === 0
              ? 'bg-royal border-royal-deep text-white font-bold'
              : depth === 1
              ? 'bg-royal-tint border-royal/30 text-royal-deep'
              : 'bg-ivory border-royal-deep/15 text-royal-deep/80'
          }`}
        >
          {node.name}
        </div>
        {hasChildren && (
          <div className="flex flex-wrap gap-4 justify-center mt-2">
            {node.children!.map((child, i) => (
              <div key={i} className="flex flex-col items-center">
                <div className="w-px h-4 bg-royal-deep/20" />
                {renderNode(child, depth + 1)}
              </div>
            ))}
          </div>
        )}
      </div>
    );
  };

  return (
    <div className="p-6">
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-lg font-semibold text-royal-deep">الخريطة الذهنية</h2>
        {onRegenerate && (
          <Button variant="secondary" size="sm" onClick={onRegenerate} disabled={loading}>
            {loading ? <Loader2 className="w-4 h-4 animate-spin ml-1" /> : <Sparkles className="w-4 h-4 ml-1" />}
            إعادة توليد
          </Button>
        )}
      </div>
      <div className="overflow-x-auto">
        <div className="min-w-full">
          {renderNode(root)}
        </div>
      </div>
    </div>
  );
}