import { configureStore } from "@reduxjs/toolkit";
import AuthSlice from "./AuthSlice";
import AdminProductSlice from "./AdminProductSlice";
import adminProduct3dSlice from "./AdminProduct3dSlice";
import ShopProductSlice from "./ShopProductSlice";
import ShopCartSlice from "./ShopCartSlice";
import AddressSlice from "./ShopAddressSlice";
import ShopOrderSlice from "./ShopOrderSlice";
import adminDashboardSlice from "./AdminDashboardSlice"

const store = configureStore({
  reducer: {
    auth: AuthSlice,
    adminProduct: AdminProductSlice,
    adminProduct3d: adminProduct3dSlice,
    adminDashboard: adminDashboardSlice,
    shopProduct: ShopProductSlice,
    shopCart: ShopCartSlice,
    shopAddress: AddressSlice,
    shopOrder: ShopOrderSlice,
  },
});

export default store;
