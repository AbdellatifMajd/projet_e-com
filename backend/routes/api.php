<?php

use App\Http\Controllers\AddressController;
use App\Http\Controllers\AuthController;
use App\Http\Controllers\CartController;
use App\Http\Controllers\DashboardController;
use App\Http\Controllers\OrderController;
use App\Http\Controllers\Product3dController;
use App\Http\Controllers\ProductController;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Route;

/*
|--------------------------------------------------------------------------
| API Routes
|--------------------------------------------------------------------------
|
| Here is where you can register API routes for your application. These
| routes are loaded by the RouteServiceProvider and all of them will
| be assigned to the "api" middleware group. Make something great!
|
*/


Route::prefix("auth")->group(function () {
    Route::post("/register", [AuthController::class, "register"]);
    Route::post("/login", [AuthController::class, "login"]);
    Route::post("/logout", [AuthController::class, "logout"]);
    
    Route::middleware('auth:sanctum')->get('/checkAuth', function (Request $request) {
        return response()->json(['user' => $request->user()]);
    });

    Route::middleware(['auth:sanctum'])->prefix('/admin')->group(function(){
    Route::get("/dashboard", [DashboardController::class, "index"]);
});
});


Route::prefix("admin/products")->group(function(){
    Route::get('/fetchAll', [ProductController::class, 'index']);      
    Route::post('/add', [ProductController::class, 'store']);     
    Route::get('/{id}', [ProductController::class, 'show']);   
    Route::put('/update/{id}', [ProductController::class, 'update']); 
    Route::delete('/delete/{id}', [ProductController::class, 'destroy']);
    Route::post('/upload-image', [ProductController::class, 'uploadImage']);
    Route::post('/{product}/3d', [Product3dController::class, 'store']);
    Route::get('/{product}/3d/status', [Product3dController::class, 'status']);
    Route::post('{product}/3d/callback', [Product3dController::class, 'callback'])
    ->middleware('verify.callback.secret')
    ->name('product3d.callback');
});

Route::prefix("shop/products")->group(function(){
    Route::get("/get", [ProductController::class, "getFilteredProducts"]);
    Route::get("/get/{id}", [ProductController::class, "getProductDetails"]);
});

Route::prefix("shop/cart")->group(function(){
    Route::get("/items/{userId}", [CartController::class, "index"]);
    Route::post("/add", [CartController::class, "store"]);
    Route::delete("/delete/{userId}/{productId}", [CartController::class, "destroy"]);
});

Route::prefix('shop/address')->group(function(){
    Route::get("/{userId}", [AddressController::class, "index"]);
    Route::post("/add", [AddressController::class, "store"]);
    Route::put("/update/{userId}/{addressId}", [AddressController::class, "update"]);
    Route::delete("/delete/{userId}/{addressId}", [AddressController::class, "destroy"]);
});


Route::prefix('order')->group(function(){
    Route::post('/create', [OrderController::class, 'createOrder']);
    Route::post('/capture', [OrderController::class, 'capturePayment']);
    Route::get("/details/{userId}", [OrderController::class, 'getAllOrdersByUserId']);
    Route::get("/details", [OrderController::class, 'getAllOrdersOfAllUsers']);
    Route::get("/{orderId}", [OrderController::class, 'getOrderDetails']);
    Route::get("/admin/{orderId}", [OrderController::class, 'getAdminOrderDetails']);
    Route::put("/admin/update/{orderId}", [OrderController::class, 'updateOrderStatus']);
});

