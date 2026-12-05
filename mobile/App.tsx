/**
 * MaxTotalSec Physical Layer - mobile app entry point.
 *
 * Navigation:
 *   Auth          -> select user, enter PIN, authenticate over Bluetooth
 *   PhysicalLayer -> BLE status, authenticated user and detected threats
 */

import { NavigationContainer } from '@react-navigation/native';
import { createStackNavigator } from '@react-navigation/stack';
import { StatusBar } from 'expo-status-bar';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import AuthScreen from './src/screens/AuthScreen';
import PhysicalLayerScreen from './src/screens/PhysicalLayerScreen';

const Stack = createStackNavigator();

export default function App() {
  return (
    <SafeAreaProvider>
      <NavigationContainer>
        <Stack.Navigator
          screenOptions={{
            headerShown: false,
            animation: 'fade',
          }}
        >
          <Stack.Screen name="Auth" component={AuthScreen} />
          <Stack.Screen name="PhysicalLayer" component={PhysicalLayerScreen} />
        </Stack.Navigator>
      </NavigationContainer>
      <StatusBar style="auto" />
    </SafeAreaProvider>
  );
}
