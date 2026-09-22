<?php

namespace App\Http\Controllers;

use App\Models\Product;
use App\Models\Product3D;
use App\Services\Product3dService;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Log;
use Illuminate\Support\Facades\Storage;

class Product3dController extends Controller
{
    public function __construct(private Product3dService $product3dService ){}
    //
    public function store(Request $request, Product $product){
        $validated = $request->validate([
            'photos' => 'required|array|min:3|max:50',
            'photos.*' => 'required|image|mimes:jpg,jpeg,png,webp',
        ]);
        
        $product3d = $this->product3dService->create(
            $product,
            $validated['photos']
        );

        return response()->json([
            'success' => true, 
            'message' => '3D model generated started successfully',
            'data' => $product3d
        ], 202);
    }


    public function status(Product $product)
        {
            $product3d = Product3D::where('product_id', $product->id)->firstOrFail();

            return response()->json([
                'success' => true,
                'data' => [
                    'status' => $product3d->status,
                    'progress' => $product3d->progress,
                    'url_glb' => $product3d->url_glb,
                    'error_message' => $product3d->error_message,
                ],
            ]);
        }


       public function callback(Request $request, Product $product)
{
    if ($request->header('X-Callback-Secret') !== config('services.product3d.callback_secret')) {
        abort(403);
    }

    $product3d = Product3D::where('product_id', $product->id)->firstOrFail();


    $data = $request->validate([
        'status' => 'required|in:processing,done,failed',
        'progress' => 'nullable|integer|min:0|max:100',
        'model' => 'nullable|file|mimes:glb', 
        'error_message' => 'nullable|string',
    ]);

    $urlGlb = null;
    if ($request->hasFile('model')) {
        $path = $request->file('model')->store("products/{$product->id}/3d", 'public');
        $urlGlb = asset(Storage::url($path));
    }

    $product3d->update(array_filter([
        'status' => $data['status'],
        'progress' => $data['progress'] ?? $product3d->progress,
        'url_glb' => $urlGlb, // reste null si pas de fichier → array_filter ne l'écrase pas dans ce cas
        'error_message' => $data['error_message'] ?? null,
    ], fn ($v) => $v !== null));

    return response()->json(['success' => true]);
}

}
