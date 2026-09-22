<?php

namespace App\Services;

use App\Jobs\Process3dJob;
use App\Models\Product;
use App\Models\Product3D;
use Exception;
use Illuminate\Http\UploadedFile;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Facades\Storage;
use Throwable;

class Product3dService
{
public function create(Product $product, array $photos): Product3D
{
    $photoUrls = [];
    foreach ($photos as $photo) {
        if ($photo instanceof UploadedFile) {
            $path = $photo->store("products/{$product->id}/3d", 'public');
            $photoUrls[] = asset(Storage::url($path));
        }
    }

    $product3d = Product3D::updateOrCreate(
        ['product_id' => $product->id],
        [
            'status' => 'pending',
            'progress' => 0,
            'url_photos' => $photoUrls,
            'url_glb' => null,
            'error_message' => null,
        ]
    );

    Process3dJob::dispatch($product3d->id);
    return $product3d;
}



public function process(Product3D $product3d): void
    {
        $product3d->update([
            'status' => 'processing',
            'progress' => 0,
            'error_message' => null,
        ]);

        try {
            $response = Http::timeout(15)->post(
                'http://127.0.0.1:5000/api/product3d/reconstruct',
                [
                    'job_id' => $product3d->id,
                    'product_id' => $product3d->product_id,
                    'photos' => $product3d->url_photos,
                    'callback_url' => route('product3d.callback', $product3d->product_id),
                ]
            );

            if ($response->failed()) {
                throw new Exception(
                    'Product 3D microservice error: ' . $response->body()
                );
            }

            // Flask a accepté la demande (202) et traite en arrière-plan.
            // La mise à jour finale du statut arrive via le webhook callback().
        } catch (Throwable $e) {
            $product3d->update([
                'status' => 'failed',
                'error_message' => 'An error occurred: ' . $e->getMessage(),
            ]);

            throw $e;
        }
    }
}