/**
 * MaxTotalSec Physical Layer - mobile app entry point.
 *
 * Navigation:
 *   Auth          -> select user, enter PIN, authenticate over Bluetooth
 *   PhysicalLayer -> BLE status, authenticated user and detected threats
 *   ControlRoom   -> responder login, pending approvals, incident detail, approve/reject
 */

import './src/services/webAlert'; // browser only: make Alert.alert show real dialogs
import { NavigationContainer } from '@react-navigation/native';
import { CardStyleInterpolators, createStackNavigator } from '@react-navigation/stack';
import { StatusBar } from 'expo-status-bar';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import AuthScreen from './src/screens/AuthScreen';
import PhysicalLayerScreen from './src/screens/PhysicalLayerScreen';
import ControlRoomScreen from './src/screens/ControlRoomScreen';

const Stack = createStackNavigator();

export default function App() {
  return (
    <SafeAreaProvider>
      <NavigationContainer>
        <Stack.Navigator
          screenOptions={{
            headerShown: false,
            cardStyleInterpolator: CardStyleInterpolators.forFadeFromCenter, // fade between screens
          }}
        >
          <Stack.Screen name="Auth" component={AuthScreen} />
          <Stack.Screen name="PhysicalLayer" component={PhysicalLayerScreen} />
          <Stack.Screen name="ControlRoom" component={ControlRoomScreen} />
        </Stack.Navigator>
      </NavigationContainer>
      <StatusBar style="auto" />
    </SafeAreaProvider>
  );
}
